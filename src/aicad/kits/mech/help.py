"""`aicad help gears` (G1 spec §3, G2a spec §4): the gear kit's reference,
the text the CLI prints and the MCP resource `aicad://reference/gears`
serves. The G2a snippets are built, and their numbers checked against the
kit, by `tests/mech/test_discovery.py`; `aicad help belts` and `aicad help screws` (R1 spec §5: a ball-screw
drive's parts and checks). Pure Python: never imports OCP or `aicad.kernel`."""
import textwrap

from aicad.kits.mech.catalogue import screw_data
from aicad.parts.bought import maker_holes

_LINES = (
    "aicad gears: involute spur, helical and internal gears, planetary sets, worms and racks, slides and lead screws "
    "(aicad.kits.mech; from aicad.kits import mech)",
    "",
    "Start at the top",
    "  a gearbox (ring fixed, sun in, carrier out): GB = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60*mm, "
    "process=\"fdm\")[0] (process=: the gears' process, a kind or one per gear)",
    "    ranked tooth sets that fit, each with its numbers (print(opts)); explain=True also lists the rejected sets "
    "near the ratio and why",
    "    or mech.Planetary(sun=12, planet=15, ring=42, module=1.5*mm, planets=3): validated; a small fault is repaired "
    "and GB.changes says what",
    "    or mech.Planetary.of(SUN, PLANET, RING, steps=(31, 32, 31, 32)) (planets=4 when even) from three spur GearSpecs, "
    "nothing repaired: a ring of other teeth than sun + 2·planet, its shift making up the difference (a refusal names "
    "the shift), or of its own module and angle at one base pitch; steps: the tooth steps of 360deg/(sun + ring) from "
    "planet to planet, for a set whose planets are not evenly spaced",
    "  GB.sun, GB.planet, GB.ring: GearSpecs, shifts set (ring = sun + 2·planet); GB.sun_planet, GB.planet_ring: "
    "Meshes",
    "  GB.ratio = 1 + ring/sun; GB.mesh_period = 360deg/ring of carrier; GB.centre_distance; GB.rim_d (the ring's "
    "outside)",
    "  poses for any crank (the carrier's turn): GB.sun_pose(crank), GB.planet_poses(crank), GB.ring_pose(), "
    "GB.carrier_pose(crank); n= lifts any of them",
    "  a pair: m = mech.Mesh(a, b) (a ring as b: an internal pair): m.centre_distance, m.working_pressure_angle, "
    "m.ratio, m.contact_ratio, m.flank_gap",
    "    m.pose_b(angle_a=0*deg, at=0*deg): b's Pose, a at the origin turned angle_a, b in direction at",
    "  one gear: mech.GearSpec(teeth, module, pressure_angle=20*deg, shift=\"auto\", backlash=None, internal=False, "
    "addendum=1.0, dedendum=1.25, root_fillet=None)",
    "    .pitch_d .base_d .tip_d .root_d .tooth_thickness .top_land .shift .undercut .backlash",
    "",
    "Draw and place",
    "  mech.gear_sketch(spec): an external gear's outline, centred, a tooth on +u: "
    "Extrude(mech.gear_sketch(GB.sun), 6*mm)",
    "  mech.ring_sketch(spec): a ring's toothed hole, a tooth space on +u: cut it from a disc on its top face,",
    "    Extrude(mech.ring_sketch(GB.ring).on(self.body.end), cut=True)",
    "  keys per tooth k: root_k, fillet_k_cw, radial_k_cw, flank_k_cw (one spline through 12 involute points), "
    "tip_k, then the _ccw side",
    "  ready-made parts: mech.SpurGear(spec, width, bore=None) (bore: a diameter, or Sketch.d_shape(...) for a "
    "D-shaft); mech.RingGear(spec, width, rim_d)",
    "    ports bottom, top, axis; they follow the project's process and material",
    "  a D-shaft bore: bore_d = fit(d, \"clearance\"); Sketch.d_shape(bore_d, flat + (bore_d - d)): across_flat runs "
    "from the flat to the far side, so it grows by the clearance too",
    "    model the bought-in shaft (a Part with process = \"none\") at the gear's pose and yield "
    "no_interference(self.sun, self.shaft) (examples/gearbox)",
    "  place with .at(pose): self.sun = mech.SpurGear(GB.sun, 6*mm).at(GB.sun_pose(self.crank));",
    "    self.planets = mech.SpurGear(GB.planet, 6*mm).at_each(GB.planet_poses(self.crank)); a crank: Angle param "
    "turns the train (-o crank=3deg)",
    "  a carrier of your own: an ordinary Part, placed .at(GB.carrier_pose(self.crank, n=-3.5*mm)), which already "
    "turns it by the crank,",
    "    so its pins go at GB.planet_poses(0*deg) in its own frame (planet_poses(self.crank) there turns them twice); "
    "each planet's bore is fit(pin_d, \"clearance\") (examples/gearbox)",
    "  mech.planar_motion(p0, p1) -> (turn deg, du mm, dv mm): the rigid motion in the plane that takes Pose p0 to "
    "Pose p1, a turn about the origin then a shift; turns of a planetary moves the sun and planets by it. It moves "
    "nothing itself and solves no linkage: place parts at poses (GB.planet_poses(crank), m.pose_b(...))",
    "",
    "Conventions",
    "  turn 0: an external gear has a tooth on +u (+x as placed), a ring a tooth space; every turn is about +z, "
    "counterclockwise",
    "  phase: b at direction θ from a turns θ + 180deg - 180deg/z_b + (z_a/z_b)(θ - φ_a); a ring as b turns "
    "β - (z_a/z_b)(β - φ_a), β = θ + 180deg",
    "  backlash: [fits] gear_backlash in project.toml (default 0.1mm, 0.05mm for cnc) thins every tooth at the pitch "
    "circle; a mesh's flank gap is (b_a + b_b)/2 · cos(pressure angle)",
    "  shift=\"auto\": x = max(0, 1 - z·sin²(α)/2) on an external gear (no undercut); a planetary's ring takes "
    "sun + 2·planet, so both meshes share one centre distance",
    "  defaults (typical for a 0.4mm nozzle): module 1.5mm (1 to 2mm; under 1mm warns), 20deg, root fillet 0.38m, "
    "top land at least the nozzle's width",
    "",
    "Checks, in an assembly's checks()",
    "  yield from GB.checks(parts=(self.sun, self.planets, self.ring))   analytic, milliseconds, each gear by its "
    "part's process (or process=, never the project's): undercut, top land, module, contact ratio (under 1.2 fails, "
    "under 1.3 warns), ring shift, coaxial, assembly, neighbour",
    "  yield mech.meshes_ok(self.sun, self.planets, GB.sun_planet)   distance() of each pair is the flank gap within "
    "0.02mm, else gear-mesh-gap: misplaced or misphased",
    "  yield mech.turns_ok(self, GB, sun=self.sun, planets=self.planets, ring=self.ring)   the solids moved rigidly to 5 "
    "crank angles over one mesh period; a touch is gear-interference, naming the angle and pair",
    "",
    "Helical and herringbone gears (G2a)",
    '  mech.GearSpec(20, 1.5*mm, helix_angle=20*deg, hand="right"): module is the normal module (BOSL2, FreeCAD, '
    "hobbing): pitch_d = z·m/cos(helix); .transverse_module, .transverse_pressure_angle (21.17deg at 20deg, 20deg)",
    "  a pair on parallel shafts: one module and helix angle, opposite hands; mech.Mesh(a, b) refuses a wrong hand "
    "naming the fix (b needs hand='left'); its centre distance uses the transverse module",
    "  backlash thins each tooth transversely: a helical pair keeps a little less flank clearance from one "
    "[fits] gear_backlash (6% at 20deg, 13% at 30deg; mesh.flank_gap)",
    "  mech.SpurGear(spec, width) twists its teeth width·tan(helix)/r from its bottom face (Extrude(..., twist=)), "
    "a twist over 360deg refused; a bore is cut at turn 0 in the gear's own axes (a D's flat where a spur gear's is)",
    "  GearSpec(..., helix_angle=30*deg, herringbone=True): one Extrude(..., twist=, herringbone=True), its halves "
    "twisting opposite ways, no axial thrust; it meshes only with a herringbone, and has no rack yet",
    "  printing: up to 30deg on FDM (a passing check notes more), 45deg as a herringbone (each half prints from the "
    "middle out)",
    "",
    "Load capacity, steel gears on bearings (examples/reducer)",
    "  R = mech.Rating(STAGE, torque=4.97*N*m, speed=1440*rpm, width=20*mm, material=\"42CrMo4\")   ISO 6336 method "
    "B: R.ft/fr/fa (the mesh forces), contact_stresses/contact_safeties (a, b; contact_stress/contact_safety the "
    "governing gear's), bending_stress/bending_safety (a, b), "
    "torque_b/speed_b (the next stage's input); yield from R.checks(): pitting (S_H >= 1), each gear's root bending "
    "(S_F >= 1.4), a helical pair's overlap ratio (a warning note under 1); a spur gear in a ring too, "
    "with rim_b= the metal behind the ring's teeth; a rack refused",
    "  a planetary stage, its ring held, the sun driven: R = GB.rating(torque=30*N*m, speed=1500*rpm, width=20*mm, "
    "material=\"42CrMo4\" or (sun, planet, ring), planet_rim=, load_sharing=)   (mech.PlanetaryRating(sun_planet, "
    "planet_ring, planets=, ring_rim=, ...) from your own meshes): R.sun_mesh and R.ring_mesh, each a Rating of the "
    "busiest planet (load_sharing K_gamma: 1 up to 3 planets, 1.2 for 4, 1.3 for 5, 1.4 over), the planets' bending at 0.7 "
    "(pushed both ways), thin rims raising the root stress; R.carrier_torque, .carrier_speed, .ring_torque, "
    ".planet_bearing_load, .planet_speed; yield from R.checks()",
    "  power lost, spur gears fed by a jet or a mist: L = mech.MeshLoss(STAGE, torque=271*N*m, speed=2000*rpm, "
    "width=40*mm, oil=\"ISO VG 68\", oil_temp=66)   NASA TP-1622: L.sliding, L.rolling, L.windage, L.power, L.least to "
    "L.most (0.32 to 1.29 of power: the spread of the tests it was compared with; wider in an "
    "ester, mech.Oil(..., base=\"ester\"), a turbine oil whose teeth slide several times easier), L.efficiency, L.efficiency_range; "
    "a ring pair too; helical refused; mech.Rating(..., oil=, oil_temp=) takes it in place of the typical 0.98",
    "  mech.BearingLoss(\"cylindrical roller\", pitch_d=, load=, speed=, oil=, oil_temp=)   one bearing's (or \"deep "
    "groove ball\", \"spherical roller\" with static_rating=); mech.PlanetaryLoss(GB.sun_planet, GB.planet_ring, "
    "planets=4, torque=, speed=, width=, oil=, oil_temp=, bearing_kind=, bearing_d=)   a stage with its ring held, "
    "the sun driven: .sun_mesh, .ring_mesh, .bearing of one planet, .power, .least, .most, .efficiency",
    "  materials: mech.GEAR_MATERIALS (42CrMo4, 34CrNiMo6 through hardened; 18CrNiMo7-6 case hardened) or "
    "mech.GearMaterial(...); application K_A 1.5, accuracy Q_v 8, face_load K_Hbeta 1.3 by default",
    "  yield from mech.ShaftLoads.of(self, self.shaft, train=train, ratings=[R1, R2], bearings=[self.bearing_a, "
    "self.bearing_b]).checks(life=20000*3600*s)   one shaft read from the model: its gears (the train's members on "
    "it), each face's middle along it and the direction to its mate, its turning sense (input=\"ccw\": the input "
    "about its own +z), its bearings' centres, its steps (its coaxial Cylinders; a pinion cut on it at its root), "
    "its keyseats (the mech.Keys jointed to it) and its coupling (its longest end past a bearing); a gear or bearing "
    "off its axis refused, naming how far",
    "  the checks: each bearing's radial and axial load, L10 life (ISO 281) and static safety; DIN 743's fatigue and "
    "static safety at the worst notch (shoulders, keyseats, notches=[(\"groove\", z, depth, r)], plain sections) "
    "against 1.2; the slope at the bearings (0.001rad), the deflection at the gears (0.01 m_n), the twist (an "
    "information against 0.25deg/m unless twist_per_m=0.25*deg); material=\"42CrMo4\" (mech.SHAFT_STEELS), fillet=0.4*mm (the "
    "model's shoulders are sharp), roughness=6.3*um, peak=2 (static), reversing=False",
    "  mech.ShaftLoads(gears=[(R, \"a\", z, toward)], bearings=[(z0, ball_bearing(\"6204\")), (z1, ...)], speed=..., "
    "turning=\"ccw\", thrust=\"cross\", steps=[(z0, z1, d)], coupling=z)   the same typed, in the shaft's own axes "
    "(+z along it, toward the mate's axis); without steps only the bearings are checked; thrust=\"cross\" (each "
    "held by a cap: thrust to the bearing it points at) or the locating bearing's index; the 62xx bearings carry "
    "their load ratings",
    "  mech.parallel_key(25*mm) is DIN 6885-1's 8x7 (t1 4, t2 3.3); yield from mech.key_checks(d, torque, length, "
    "hub=\"steel\")   the hub-side pressure against 100MPa (50 on cast iron)",
    "  self.key = mech.Key(d=25*mm, length=16*mm); joint(self.shaft.key_seat, self.key.seat, flip=True)   the key "
    "as a part, its seat on the keyseat's floor (a port of your shaft); its trait \"key\" takes it off with its shaft "
    "in the build order; mech.Key(..., middle=z) builds it in its shaft's own axes instead (a coupling's key, fitted "
    "last and taken off first)",
    "  build order: two gears in mesh (trait \"gear\": SpurGear, RingGear, or your part with traits = "
    "frozenset({\"gear\"}) and spec = its GearSpec, its teeth about its own +z) slide out of mesh along their axis, "
    "a helical pair turning; a herringbone does not",
    "",
    "Compression springs (EN 13906-1, typical; examples/valve; aicad help fluid has the whole API)",
    "  SPRING = mech.CompressionSpring(1.9*mm, 17*mm, 6, 46*mm)   wire d, mean D, active coils, free length; "
    "yield from SPRING.checks(shortest, longest) the static range; self.spring = mech.CoilSpring(SPRING, length) "
    "the part",
    "  yield from SPRING.fatigue_checks(shortest, longest, cycles=1e7, peened=False)   the corrected stroke "
    "tau_k2 - tau_k1 against the wire's Goodman line (EN 13906-1 by VDFI L-001: 10^7, 10^6 x 1.1 to 1.17; "
    "stainless_302, music_wire); under 10^4 cycles a spring is loaded statically",
   
    "",
    "Springs between moving parts (members, E4; EN 13906-2 extension springs)",
    "  LIFT = mech.ExtensionSpec(1.4*mm, 12*mm, 34, initial_stress=110)   wire d, mean D, active coils, its initial "
    "tension (initial=6*N, or its stress in MPa); loops=\"full\" (L_H = D_i) or \"half\", free= L0 inside its loops "
    "(default (n + 1) d + 2 L_H), material=\"music_wire\", longest= a maker's L_n; LIFT.rate, LIFT.force(L), "
    "LIFT.stress(L), LIFT.hook_bending(L), LIFT.hook_torsion(L), LIFT.longest",
    "  self.spring = mech.ExtensionSpring(LIFT, self.base.hook, self.arm.hook, pin=4*mm)   hooked between two frame "
    "ports (n: the pin's axis; pin= the pins' diameter, under L_H - d, the ports at their centres); "
    "mech.SpringBetween(SPRING, a, b, axis_guided=True) a CompressionSpring seated between two (no pin=), drawn as "
    "the tube its coils fill (a stem or its rod stands inside it). The kernel "
    "draws it between its ports and turns_ok re-solves it at every pose (it stretches, never rides one arm rigidly), "
    "its coil swept against everything, its loops against all but their pins' parts (the overlap lint alike)",
    "  yield mech.springs_ok(self, [self.lower, self.upper], steps=8)   every spring at every pose (each motion's "
    "samples, several on a grid; a mech.Follower solved at each) and as built: its length and force, the body's "
    "corrected stress against 0.45 Rm, a loop's bending 0.75 Rm and torsion 0.40 Rm (stainless_302: 0.35, 0.55, "
    "0.30), never slack (L >= L0), within L_n; its spec's own (index, initial tension; a compression spring's stress "
    "at solid and buckling)",
    "",
    "Worm and wheel (G2a)",
    "  DRIVE = mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)   module is the worm's axial "
    "module (KHK); or lead_angle= in place of worm_d",
    "    DRIVE.ratio 30, DRIVE.lead_angle 6.12deg, DRIVE.lead 4.712mm, DRIVE.centre_distance 29.5mm, "
    "DRIVE.self_locking: likely below 4deg, possible to 11deg, no above (never guaranteed: friction decides)",
    "  self.worm_axis = DRIVE.worm_frame()   the worm's axis, centre_distance from the wheel's, along +y (at= turns "
    "it about the wheel), u toward the wheel",
    "  self.worm = mech.Worm(DRIVE, 30*mm).on(self.worm_axis, turn=a)   its origin at its mid-length, a thread "
    "facing the wheel at turn 0; a ZI worm (its thread an involute helicoid, swept by HelicalSweep), about 1 to 2s "
    "to build (1 to 4 starts)",
    "  self.wheel = mech.WormWheel(DRIVE, 8*mm).at(DRIVE.pose_wheel(a))   its origin at its mid-plane: a helical "
    "gear of the worm's lead angle and hand",
    "  the wheel is not throated: point contact, what printed worm drives use (a throated wheel is later); grease it",
    "  its envelope: DRIVE.worm_tip_d 17mm, DRIVE.wheel_tip_d 47.98mm; DRIVE.envelope(worm_length=30*mm, "
    "wheel_width=8*mm)[\"wheel\"][\"n\"]: each member's (lo, hi) along u, v and n of the worm frame; the wheel's "
    "rim reaches ±wheel_tip_d/2 along the worm's axis, so a motor flange on that axis sits beyond it",
    "  printing: a worm on its end overhangs at its flanks: allow potential-overhang on it with that reason; a lead "
    "angle under 3deg notes it (print the worm lying down, or more starts)",
    "",
    "Racks (G2a)",
    "  RACK = mech.Mesh(PINION, mech.RackSpec.of(PINION))   RACK.travel_per_turn = pi·m·z (24 teeth at m1.5: 113mm), "
    "RACK.travel(angle)",
    "  self.rack = mech.Rack(PINION, 80*mm, 10*mm).at(RACK.pose_b(angle_a=self.turn, at=-90*deg))   the pinion "
    "at the origin turned self.turn, the rack below it; the rack runs its length along +x from its origin (its "
    "middle at the pinion: its origin length/2 behind), pitch line on +x, teeth +y, a tooth space at x = 0; height "
    "from its back to its tips; printed on its side",
    "  ports: pitch (on the pitch line, u +x the way it travels), back (the mounting face opposite the teeth: "
    "joint(self.rack.back, self.carriage.mount, offset=(30*mm, 0*mm, 0*mm)), the offset along the rack)",
    "  a helical rack takes the hand opposite its pinion's, as an external pair does: RackSpec.of(pinion) gives it",
    "  mech.Rack(..., segments=2): pieces cut at tooth spaces, teeth in phase; on FDM a rack longer than the bed "
    "notes rack-longer-than-bed, naming the fewest segments that fit",
    "  mech.Rack(..., back_holes=(hole.pilot(M3, kind=\"forming\"), [20*mm, 60*mm])): mounting holes in the back "
    "face at mid-width, each on the piece that holds it (a spec, so hole.insert(...) works too, or a diameter); as "
    "deep as the bar under the roots allows less min_wall ((hole, xs, depth) sets it); deeper, off the end or across "
    "a joint is refused",
    "",
    "Frames: where each port and pose puts things (a frame: origin; u, v, n)",
    "  DRIVE.worm_frame() (at=0deg): origin (centre_distance, 0, 0) at the wheel's mid-plane; u -x (toward the "
    "wheel), v +z (the wheel's axis), n +y (the worm's axis); at= turns it about the wheel's axis",
    "  self.rack.pitch: origin at the rack's x = 0 on its pitch line, z = 0; u +x (its travel), v -z, n +y (toward "
    "the pinion); self.rack.back: origin (0, h_a·m - height, 0) (the back face, at -8.5mm for 10mm at m1.5), u +x, "
    "v +z, n -y (outward); both in the rack's frame as placed (at=-90deg: as in the world)",
    "  a gear's own origin is on its axis at its bottom face (a WormWheel's and a Worm's at their middle), so a "
    "Pose's n is that face's height: self.pinion.at(Pose(0*mm, 0*mm, 6*mm, turn)) puts its bottom face at z = 6mm",
    "  train.poses(a)[member]: a Pose(u, v, n, turn) in the assembly's frame (x, y, z of the member's own origin, "
    "its turn about +z), for .at(pose); a worm's only .turn counts: .on(self.worm_axis, turn=poses[self.worm].turn)",
    "  mech.Train(..., frame=self.shafts_at): the train's axes laid in a Datum.frame of the assembly (its n the "
    "input's axis): train.place(poses) places every posed member through it, train.put(part, pose) one part (a "
    "spacer or key built in a member's axes); without a frame put is part.at(pose)",
    "",
    "Trains: one input, every member's motion and pose (G2a)",
    "  train = mech.Train([(DRIVE, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90*deg)], "
    "same_shaft=[(self.wheel, self.pinion, 6*mm)], carried=[(self.carriage, self.rack)])",
    "    carried: parts fixed to a member (a carriage on the rack's back, a screw in it), moved with it by turns; "
    "place them on the member yourself (joint), poses does not",
    "  the first link's a is the input (a worm must be); train.ratio (the last member per input turn: mm for a rack), "
    "train.per_turn(self.rack, of=self.wheel) 113mm",
    "  positions: train.poses(a), train.input_at(member, position) (a gear's turn, a rack's origin along its "
    "travel); changes: train.motion(member, a), train.input_for(member, change) (what over= takes)",
    "  create the members unplaced, make the train, then place them: poses = "
    "train.poses(train.input_at(self.rack, self.x)); self.wheel.at(poses[self.wheel]); "
    "self.worm.on(self.worm_axis, turn=poses[self.worm].turn)",
    "    input 0 is not position 0: the pairs' phases place the members, so a rack is placed by input_at "
    "(self.x, the rack's origin along its travel: -100mm puts the pinion 100mm along a 120mm rack, the start of "
    "an 80mm stroke toward +x)",
    "",
    "Proving pairs over their motion (G2a)",
    "  yield mech.meshes_ok(self.worm, self.wheel, DRIVE)   any Mesh (gears, a rack) or WormPair: the flank gap",
    "  yield mech.turns_ok(self.pinion, self.rack, RACK)   one pair over one period (a tooth, a rack's pitch, a worm's "
    "lead) at steps=5 samples, each solid moved in its own frame, never rebuilt; every sweep starts where the "
    "members are placed",
    "  a slide in two checks:",
    "    yield mech.turns_ok(self, train)   one period finely, at any position: the teeth mesh (each link's two "
    "members, over train.period, the longest link's)",
    "    yield mech.turns_ok(self, train, over=train.input_for(self.rack, 80*mm), steps=16, also=[(self.carriage, "
    "self.rail)], name=\"stroke\")   the whole stroke coarsely, from its start: build the rack there (input_for is a "
    "change from where it is); a given over is sampled at both ends, steps + 1 samples, about one per 5mm of "
    "rack, so a rack too short fails gear-mesh-gap where it runs out",
    "    also= pairs keep a moving part off another (a rack passing the worm, the carried carriage passing a fixed "
    "rail); a pair with neither part moving is refused, naming carried=; a pair is measured only at the steps where "
    "its moved boxes come within 1mm, so list them freely (the pass counts the pairs never that near)",
    "  a touch is gear-interference naming the step and the pair; a pair farther apart than in mesh (its flank gap "
    "+ 0.25·module) is gear-mesh-gap: out of mesh, a rack run off its end",
    "",
    "Slides and lead screws (D1): one more motion kind for Train and turns",
    "  slide = mech.Slide(self.carriage, along=\"+z\", range=(0*mm, 60*mm), at=self.travel, "
    "carried=[self.bearings, self.tube], rides=[self.rods, self.screw])",
    "    along: \"+x\" ... \"-z\" or a direction (x, y, z), in the assembly's axes; at: where the part is built "
    "(default the range's low end); range, at and slide.to() positions are on one scale along the slide that you "
    "choose, not offsets from the part's placement: position p moves the part p - at from where it is built (placed "
    "at x = 40mm + travel: range=(-50*mm, 130*mm), at=40*mm + travel, or the same motion as range=(-90*mm, 90*mm), "
    "at=travel); carried parts move with it; rides (rods, a rail, the lead screw: what it touches "
    "by design) are never swept against the moving parts",
    "  yield mech.turns_ok(self, slide)   the whole range, continuous, both ends; over=20*mm: from where it is built, "
    "that far",
    "  yield reach(self.plate.screws, at=slide.to(60*mm))   reach with the carriage raised (a Moved): only the slide's "
    "part and its carried= move, so a part riding on the carriage (a clamped tool) belongs in carried=; one left out "
    "stays put, and a failure names it",
    "  reach(..., room=18*mm), hex_key(room=), ball_key(room=): where the hand grips the key, the free length from the "
    "head's top to where the Ø20mm hand zone starts (default the key's long arm, DIN 911's l1, in the socket; 18mm on "
    "an M3's 2.5mm key is its short arm); a blocked key's failure lists the grips and ball-end tilts that clear it",
    "  lead = mech.LeadScrewPair(self.screw, self.nut)   a LeadScrew (or lead_screw(\"Tr8x2\")) and its FlangeNut: "
    "lead.lead 2mm, lead.travel(360*deg) -2mm (a right-hand screw turned counterclockwise about +z draws its nut "
    "toward -z)",
    "  train = mech.Train([(lead, self.screw, self.nut)], carried=[(self.carriage, self.nut), (self.bearings, "
    "self.nut)], rides=[self.rods])",
    "    train.kind(self.nut) \"lift\" (mm along the screw's own z); a link's b may be the Slide itself: "
    "mech.Train([(lead, self.screw, slide)]); a gear link may drive the screw (same_shaft)",
    "  yield mech.turns_ok(self, train, over=60*mm)   the nut's 60mm: 30 turns of a 2mm lead (over= a length, the "
    "nut's change, or the screw's turn; required when the nut is the b, and defaulting to the rest of the range when "
    "a Slide is)",
    "  a stroke is swept continuously: 10 steps (steps=), both ends; each moving part against every other child but "
    "the screw and the rides (a gear or pulley on the screw's end included). Translating parts are bisected between "
    "the samples until proved apart (to 0.1mm of stroke); a turning gear or pulley is checked at the samples, and a "
    "contact found there bisected back to where it starts. A part in the way fails (a plain failed check), naming "
    "where they first meet (to 0.1mm): shorten the stroke, move the part; a still part that touches a moving one "
    "where both are built is named for carried= (it may ride on it)",
    "  a Slide as a lead screw's b: over= defaults to the rest of its range and may not leave it; Slide.to() keeps "
    "to the range too",
    "  a belt link (G2b): mech.Train([(self.belt, self.pulley, slide)]), a the Pulley that drives the belt, b always "
    "a Slide of the part holding its clamps: train.kind(self.carriage) \"belt\", the pulley's pitch radius per "
    "radian (a 20T GT2 pulley: 40mm a turn); train.motion and input_for read it along the slide's +, as its real "
    "direction is the layout's: turns measures it and says so (\"a + turn of pulley moves carriage -x\"); every "
    "stroke that moves a belt's clamps or wraps re-solves its band at each step and sweeps it against all but its "
    "wraps and clamps (\"belt re-solved at every step\"), and fails at a step that would stretch the belt (a clamp "
    "run into its pulley); train.poses places the rest, not the carriage: place it yourself (its Slide's at=)",
    "  a rack long enough for a stroke: mech.Rack.for_stroke(mech.RackSpec.of(PINION), 100*mm, PINION) = the "
    "stroke + the pinion's tip diameter + 2 pitches, in whole pitches",
    "  load-path (info): a FlangeNut whose flange looks down hangs its carriage from the nut's screws: put the "
    "flange under the carriage so the load bears on it",
    "",
    "Swings (G2b): what takes one (aicad help mech.Swing)",
    "  swing = mech.Swing(self.horn, about=self.servo.shaft, range=(0*deg, 30*deg)): a part turned about a frame or "
    "datum port of a child over a range (a servo's horn)",
    "  takes a Swing:",
    "    mech.turns_ok(self, swing), mech.turns_ok(self, [swing, follower])   its whole range, each mech.Follower solved at "
    "each sample (no over=, no allow=)",
    "    reach(..., at=swing.to(20*deg))   a position inside its range (one outside is refused): alone, in a list with "
    "slides' positions, or in any_of([...])",
    "    mech.Follower(part, along=\"+z\", rides_on=swing), mech.lifts_ok(servo, follower)   a part the swing lifts, and "
    "the servo's torque for it",
    "    cables_ok(self, by=[slide, swing])   in by=, not at=: the motions that move the cables' ends, clips and "
    "chains, each kept by build(); it samples the swing's turn (aicad help cables)",
    "    self.port(\"lift\", swing)   a sub-assembly exports it, as it does a Slide (aicad help addressing)",
    "    mech.drives_ok(motor, swing, speed=30*rpm, accel=0.5*s, ratio=50)   a Nema, DcMotor or Servo on its turn: the "
    "statics (weight, springs, loads=[Load(...)] at the tip) and the inertia by virtual work (E5)",
    "    mech.balance_ok(self, [swing, ...])   its springs against its weight over the range (E5)",
    "    mech.Belt(..., tensioner=swing)   a roller turned on its eccentric about a pivot off its axis; belt_ok reads "
    "the belt across the swing's range (aicad help belts)",
    "  takes no Swing yet (each refuses one, naming what it takes):",
    "    mech.covers_ok(tip, area, by=[...])   Slides only: a tip's reach over a swing's arc is not checked",
    "    turns over two joints   mech.turns_ok(self, [shoulder, elbow]) sweeps each continuously on lines of the "
    "other; mech.grid_ok(self, [shoulder, elbow], lines=4) reads a grid of their static poses (aicad help mech.grid_ok)",
    "",
    "Spins: a part that turns without end (aicad help mech.Spin)",
    "  spin = mech.Spin(self.impeller, about=self.motor.shaft, symmetry=14): an impeller, a fan, a pulley or a disc "
    "on its axis; carried= turn with it, rides= are never swept against it",
    "    mech.turns_ok(self, spin)   the whole turn by its revolved envelope (every angle at once, in seconds); only a "
    "pair reaching inside it (a volute's tongue) is swept over one period, 360/symmetry deg; alone, never in a list",
    "    about a motor's shaft port   the shaft turns with the rotor: a hub's bore on it is no clash (no rides=[motor])",
    "    reach(..., at=spin.to(30*deg))   the rotor turned there",
    "",
    "Linkages: the motions of a mech.Linkage's drive (aicad help mech.Linkage)",
    "    drive=\"ram\" (a LinkSlide's name)   a cylinder, press or lead screw drives it: its coordinate is a length, "
    "range=, at=, to(12*mm) and its poses in mm (mech.tie(lk, to=screw_turn, ratio=lead/360): mm per deg)",
    "    cables_ok(self, by=[lower, upper])   each drive sampled over its range; a linkage grounded on another's link "
    "(a lamp's upper arm on the lower's elbow block) is carried by it: list both",
    "    reach(..., at=[lower.to(30*deg), upper.to(-20*deg)])   positions together, in any order: the upper turned on "
    "the elbow block, then carried by the lower",
    "    aicad render --animate shoulder,elbow   motion ports moved together, the nested one carried",
    "",
    "Ties: one motion's coordinate a function of another's (W2, aicad help mech.tie)",
    "  mech.tie(driven, to=driver, ratio=1.0, phase=0)   driven = ratio x driver + phase (phase in the driven unit, "
    "deg or mm; a ratio is given across units: mech.tie(feed, to=screw_turn, ratio=5 / 360), mm per deg)",
    "  ties a Slide, a Swing, a Linkage or a CamDrive, either end; a Spin, a Train, a gear pair or a Follower keeps "
    "its own proof and is refused",
    "  recorded as driver.ties and driven.tie; the driven motion is built where the tie puts it (its at= left out) "
    "and runs the driver's range mapped (a Slide within its own rails)",
    "  mech.Swing(part, about=, range=None)   a part turned at a ratio (an oil pump's outer rotor at 8/9 of the "
    "crank): its range is its tie's; untied it is refused where it is first used",
    "  every reader moves the family on one free coordinate: aicad.mechanism.Mech's coordinates are the free ones, "
    "and driver.to(x) moves every motion tied to it",
    "  refused (bad-tie): a motion tied twice, to itself or round a loop; after a check read either motion; after "
    "a linkage's or cam drive's place() at another build pose; a Swing or Slide with its own range and no at= (its "
    "part stands at the low end) that the tie builds elsewhere; a Linkage that does not assemble over the mapped range",
    "  turns_ok(self, [swing, follower]) of a tied swing sweeps its family with the follower solved on it",
    "",
    "Spaces: checks over a family of poses or configurations (W2, aicad help mech.grid_ok, mech.every_ok)",
    "  mech.poses_ok(self, [shoulder, elbow], at=[{shoulder: 90*deg, elbow: 150*deg}], names=[\"folded\"])   named "
    "poses, each a static clash check of every pair turns_ok would sweep (a tied motion's value read through its tie)",
    "    aicad render, measure and export --pose folded   the model at that pose, nothing rebuilt (or --pose "
    "shoulder=90deg,elbow=150deg, motion ports' values); gap(a, b, at_least=, at=self.shoulder.to(90*deg)) reads a "
    "gap there",
    "  mech.grid_ok(self, [shoulder, elbow], lines=4)   every point of a grid of their free coordinates (both ends, 4 "
    "intervals, where built): the cheap look at a space; turns_ok of the list proves each line continuously",
    "    each reports how many poses are clear and the closest pair with its pose; fast prunes as a sweep's samples "
    "do, heavy reads every pair at every pose exactly; read as turns_ok reads them: allow= as its (slides), each "
    "line's clear and fix, a linkage's rides= pair forgiven at a pose at its range end",
    "  KEYS = mech.Space(params={\"cut_1\": range(8), ...}, where=lambda c: ...)   a discrete product of params with "
    "a filter; len(KEYS) counts it",
    "  mech.every_ok(\"only the true key opens\", KEYS, test, expect=\"one\", margin=0.1*mm, clear=0.05*mm, what=\"key\")   "
    "test(config) -> a margin (>= 0 passes) or a bool over every configuration; the count held to expect (one, all, "
    "none, a number), every failing margin at or under -margin= and every passing one at or over clear= (in the test's "
    "unit), the closest failing configuration named; KEYS.scan(test) reads the same margins for a check of your own",
    "    heavy=lambda c: Plug(**c)   at --level heavy, the k (3) passing configurations of least margin and the k "
    "failing of greatest built and read for overlapping parts: the geometry must agree with the test",
    "",
    "Events: when along a motion a part gets somewhere (W2, aicad help mech.event)",
    "  e = mech.event(\"clamp closes\", self.turn, self.inner.clamp_edge, along=\"+x\", reaches=0*mm)   the free "
    "coordinate's value (a tied motion's: its root's) where the part's origin (or a frame port's) first reaches the "
    "value along the direction, found by bisection to 1e-6 of the range; reaches=self.housing.ramp_top (a frame or "
    "datum port): where it reaches that port's plane, along its normal, the port where the state puts it",
    "  yield mech.before_ok(e1, e2, margin=2*deg)   e1 at least margin before e2, both on one coordinate, beyond the "
    "bisection's error (within it: too close to tell); an event that never happens over the range fails, saying so",
    "",
    "Refusals (bad-gear, at the line) and their fixes",
    "  undercut at an explicit shift: shift=\"auto\", or more teeth",
    "  pointed teeth (top land 0 or less): less shift, a smaller addendum, more teeth; pointed only after the "
    "project's backlash: the sketch's refusal names the most backlash that keeps a tip",
    "  a Mesh of different modules or pressure angles (but spur gears of one base pitch, module x cos(angle), mesh), "
    "a ring as a, a ring no larger than its mate",
    "  counts that are not a planetary set: the ring is repaired to sun + 2·planet, or the sun by a tooth or two for "
    "(sun + ring)/planets; otherwise the nearest valid sets are listed",
    "  options() with no survivor: the nearest rejected sets with their reasons, and the fix for those reasons: a top "
    "land wants a wider fits_in (a larger module), less backlash or a smaller nozzle; a rim, a wider fits_in or a "
    "smaller module",
    "  a helical pair of different helix angles or one hand, a herringbone with a plain helical gear; a helical ring "
    "(not yet); a WormPair given both worm_d and lead_angle, or a root under 0; a rack of another module, angle or "
    "hand (RackSpec.of(pinion) makes the right one); a Train member reached from no link, a rack driving one, a "
    "worm that is not the input in train.poses",
    "",
    "Printing (designing-for-fdm, Gears): print gears flat; a D-shaft bore, not a round press fit; planets slide in "
    "axially; raise gear_backlash if they bind",
)


def gears_text() -> str:
    """The text of `aicad help gears` and of `aicad://reference/gears` (no trailing newline): the kit's layers,
    from `Planetary.options` down to `gear_sketch`, its conventions, its checks and its refusals with their fixes."""
    return "\n".join(_LINES)


# G2b: `aicad help belts`, its worked example built by tests/test_belts_help.py
BELT_EXAMPLE = '''from aicad import Assembly, Box, Holes, Part, hole, joint, mm, s, xyz
from aicad.kits.mech import clamp_pitch_offset
from aicad.kits import mech
from aicad.kits.mech import Idler, Nema, Pulley

R = Pulley(20).spec.pd / 2  # the 20T's pitch radius: the top run's y
OFF = clamp_pitch_offset(mech.belt_clamp()) * mm  # a clamp's pitch line, off its slot's centre line


class Carriage(Part):
    """A carriage over the top run, a toothed clamp at each end (ridges on -v, toward the pulleys' centres)."""

    process = "fdm"

    def build(self):
        self.block = Box(80 * mm, 14 * mm, 11 * mm).at(0 * mm, R, 2.5 * mm)
        self.clamp_a = Holes(mech.belt_clamp(), at=[xyz(x=-30 * mm, y=R - OFF)]).through(self.block.top)
        self.clamp_b = Holes(mech.belt_clamp(), at=[xyz(x=30 * mm, y=R - OFF)]).through(self.block.top)
        self.port("a", self.clamp_a)
        self.port("b", self.clamp_b)


class Slider(Part):
    """The idler's slider: the tensioner's slide moves it (a slot and a pull screw in a real design)."""

    process = "fdm"

    def build(self):
        self.body = Box(20 * mm, 24 * mm, 4 * mm).at(0 * mm, 0 * mm, -5 * mm)


class Axis(Assembly):
    """One belt axis: a NEMA 17 and a 20T pulley at x -150, a 20T idler on a tensioner at x 150, the belt clamped at
    the carriage; the belt's plane at z 10."""

    def build(self):
        self.motor = Nema(17, 40 * mm).at(-150 * mm, 0 * mm, -2 * mm)
        self.pulley = Pulley(20)
        joint(self.motor.shaft, self.pulley.bore)
        self.slider = Slider().at(150 * mm, 0 * mm, 0 * mm)
        self.idler = Idler(20).at(150 * mm, 0 * mm, 5.75 * mm)
        self.carriage = Carriage()
        self.tension = mech.Slide(self.slider, along="+x", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.idler])
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.carriage.a, self.carriage.b),
                              tensioner=self.tension)

    def checks(self):
        travel = mech.Slide(self.carriage, along="+x", range=(-90 * mm, 90 * mm), at=0 * mm)
        yield from mech.belt_ok(self.belt, slide=travel)
        yield mech.turns_ok(self, travel)
        yield mech.drives_ok(self.motor, mech.Train([(self.belt, self.pulley, travel)]), accel=2000 * mm / s**2,
                          speed=200 * mm / s)
'''

_BELT_LINES = (
    "aicad belts: GT2 belt drives (aicad.kits.mech.Belt, belt_ok, drives; its pulleys and idlers)",
    "",
    "A belt is declared, not drawn: name its wraps in order along the belt and how it ends; aicad solves its path at",
    "the pitch line once the assembly is placed, and builds its body, the band (a child part, process none, gt2_belt).",
    "  self.belt = mech.Belt([(self.pulley, \"ccw\"), (self.idler, \"ccw\")], ends=(self.carriage.a, self.carriage.b),",
    "                        width=6*mm, tensioner=self.tension)",
    "  wraps   a Pulley (it drives: its teeth are loaded), an Idler (toothed or smooth), a BallBearing, or a stack of",
    "          them (mech.IdlerStack([self.b1, self.b2]): a smooth idler); each with its sense, \"ccw\" or \"cw\", as the belt",
    "          goes round it seen from the belt plane's side (from +z for a flat belt; +x or +y when it stands up)",
    "  open    ends=(a, b): the belt clamped at the carriage (Prusa, Ender, Voron, EleksDraw): ends[0] is the clamp the",
    "          belt leaves toward its first wrap; its length to cut is the path and both clamps' teeth, to an even mm;",
    "          open belt is sold by the 100mm",
    "  closed  closed=True: a loop between shafts, snapped to a Gates 2MR or hobby stock length its tensioner reaches",
    "  profile profile=\"HTD 8M\": an 8mm-pitch curvilinear belt (a car's cam belt, an industrial drive), width 20, 25,",
    "          30, 40, 50 or 85mm (Misumi H8M); its sprockets Pulley(spec=mech.htd8m_pulley(21, belt=25*mm)) (18 teeth",
    "          up, unflanged by default; subclass Pulley to draw your own), its rollers Idler(spec=mech.htd8m_idler(",
    "          60*mm)); belt_ok reads its own rules: 18 grooves least, idlers 50mm on the teeth and 120mm on the back",
    "          (Elatech), the closed lengths sold (Misumi H8M, 288 to 2400mm), an 8mm tooth; SDP/SI's stiffness",
    "          and working tension, its installed tension assumed (an automotive cam belt's)",
    "  plane   every wrap's belt port on one plane (its axis square to it) within 0.5mm and 0.25deg, the clamps' exits",
    "          on it: a belt that changes height or crosses (CoreXY) is bad-belt",
    "  bad-belt (at your line, with the fix): ends swapped (the belt doubles back on itself), a span that runs through",
    "          an idler, a wrap the belt runs straight past (untouched), an idler behind a clamp (the clamp's u faces",
    "          away), a bearing stack not on one axis, crossing spans, a wrap or a clamp off the plane, a toothed wrap on",
    "          the belt's back, ends that are not clamp frames, a tensioner that is not a Slide or Swing of one of",
    "          its idlers (or a Swing of range=None),",
    "          a span square to the slide (a turn would not move it), a closed loop with ends=",
    "",
    "Clamps: mech.belt_clamp(width=6*mm, teeth=8) is a printed tooth clamp, a slot dropped into a face with ridges on",
    "its -v wall (teeth_on=) that the belt's teeth sit between; a port on it is an end. Its holes have roles: clamp",
    "(the slot) and teeth (the ridges). The belt leaves the slot's end that faces its next wrap, on its pitch line:",
    "mech.clamp_pitch_offset(spec) (0.314mm) from the slot's centre line, away from the ridges, and on its mid-plane",
    "(half the belt's width + 0.5mm below the face). teeth=False is a plain slot for a screwed plate. A Datum.frame",
    "port at the pitch line, its u along the belt toward the next wrap, is an end too (it holds six teeth, 12mm).",
    "",
    "Tensioners: tensioner= the mech.Slide that moves an idler (its slider, the idler carried), or the mech.Swing that",
    "turns one about a pivot off its axis (an automotive tensioner's roller on its eccentric hub, turned about the",
    "hub's bolt: mech.Swing(self.roller, about=self.hub.bolt, range=(-45*deg, 45*deg), carried=[self.hub]));",
    "lockable=False for a free spring (a warning that cites Gates p. 68: never sprung on a drive that reverses).",
    "belt_ok re-solves the belt at a slide's two range ends, or across a swing's range (12 steps: an eccentric past",
    "its line of action gives back what it took up): its take-up is the change in the belt's path, not the chord the",
    "roller moves through. A stroke that moves a tensioner's idler changes the belt's length by design, so turns does",
    "not hold the length for it.",
    "",
    "belt_ok(belt, slide=None) yields one check per rule (Gates LP&P is Gates' Light Power & Precision manual):",
    "  teeth      each loaded pulley's teeth in mesh, floor(arc x n / 360): an error at 2 or fewer, a warning at 5, 4",
    "             or 3 (belt-mesh; Gates' x0.8, 0.6, 0.4 on its rating), else pass (Gates pp. 68, 104)",
    "  wrap       a loaded pulley's wrap: a warning under 60deg (belt-mesh; Gates p. 68)",
    "  smallest   a toothed wrap under 12 teeth is an error (Gates Table 9); 16 to 20 preferred (typical)",
    "  idlers     a smooth idler: a warning under 12.7mm on the belt's back, under 25.4mm on its teeth (Table 9: noise",
    "             and wear); F623s on the teeth warn, an F695 stack on the back passes",
    "  faces      a pulley's face under the belt + 1.0mm flanged (+ 3.0 unflanged), an idler's under the belt's width:",
    "             a warning (Gates Table 23)",
    "  clamps     under six teeth a belt end is an error (Polytech); so is its line straying more than 0.2mm (assumed)",
    "             across the grip from its span's tangent: the belt would bend at the clamp's mouth",
    "  spans      the loop's length change over the whole stroke, as tension EA·dL/L: an error past the stroke limit",
    "             T_min·L/EA (Gates' minimum running tension, Table 7; 0.35mm on a 634mm 6mm belt) and in turns too",
    "             (Rehorst; Gates p. 64); a span more than 0.25deg (assumed: Gates' 1/4, unit unread) off the slide",
    "             also warns belt-align. No slide=: only the angle between the two clamps' spans",
    "  length     an open belt's length to cut; a closed loop's stock length, an error when none is reachable",
    "  tensioner  a warning with no tensioner, a free spring, or a range that takes up less than 2mm + T·L/EA +",
    "             2 x slack (+ 4 x Table 11's centre-distance tolerance on a closed loop); slack= is the idler travel",
    "             for installation, 2mm by default (aicad's; Gates: 'determined experimentally')",
    "  tension    info: Gates' minimum and general tension per span, and the pluck frequency on the longest span at",
    "             11.0 g/m and 6.7 g/m (the sources disagree)",
    "  frame      the belt's tension alone on the parts that close its loop (a holds_ok(...) of it, else the parts",
    "             between its wraps; E1): an error when the slack its frame's give takes up (sum F·delta / T) passes",
    "             the tensioner's take-up, naming the tension it can reach (a linear estimate, the belt's stretch",
    "             counted); fixity-decides when only pinned joints do; with no tensioner, belt-tensioner when the",
    "             slack moves its tension past Gates' minimum (T_min·L/EA); a frame it cannot model passes, saying why",
    "             (aicad help structure)",
    "Warnings are allowable by code, self.allow(\"belt-idler\", reason=...): belt-mesh (teeth, wrap), belt-idler,",
    "belt-face, belt-tensioner, belt-align (spans), inertia-ratio (drives), servo-preload (lifts), rod-sag (sag).",
    "A belt rule's warning flags its belt: self.allow(\"belt-idler\", on=self.belt, reason=...) covers that belt's",
    "only, not a second belt's.",
    "",
    "Slides: mech.Slide(part, along=, range=, at=) as on aicad help gears: range, at and slide.to() positions are on",
    "one scale along the slide that you choose, not offsets from the part's placement; position p moves the part",
    "p - at from where it is built (its placement is never read).",
    "",
    "Motion: a belt is a Train link, (belt, pulley, slide): the slide moves the pulley's pitch radius per radian",
    "(40mm a turn on a 20T). Which way a + turn moves the slide is measured at build, from the layout:",
    "s·sign(z·N)·sign(d·u) (s the wrap's sense, z the pulley's axis, N the belt plane's normal, d the span at the",
    "clamp the slide holds, u the slide's direction); a Train's stroke, turns(self, train, over=), says it. Any",
    "turns stroke that moves a belt's clamps or wraps re-solves its band at every step, sweeping it against",
    "everything but its wraps and its clamps' parts (the band's teeth sit in a pulley's grooves: no_interference with",
    "them fails by design). A stroke that would stretch an open belt (its length ranging past the stroke limit)",
    "fails at that step, as does a path the stroke makes unroutable. A clamp running into a flange is the",
    "carriage's own sweep. reach(...,",
    "at=slide.to(100*mm)) also re-solves it at that position, a list of positions [x.to(100*mm), y.to(0*mm)] together.",
    "Two axes: mech.turns_ok(self, [x_slide, y_slide]) sweeps the rectangle, each pair along its own lines at a spacing",
    "under the pair's combined width, and a belt on either re-solved; the slides square to each other, or along one",
    "line (two carriages on one rail: swept along their relative travel). A Swing (a horn turned about a servo's",
    "shaft) and a Follower riding it: the follower rises against the built root's gravity, checked at the steps,",
    "and a touch there is bisected back to where it begins. What takes a Swing, and what takes none yet (a",
    "tensioner, covers, drives): aicad help gears, \"Swings\".",
    "",
    "Sizing: mech.drives_ok(motor, train, accel=, speed=) (Oriental's chain: the torque at speed against the MOONS-shape",
    "pull-out by rpm, labelled typical for a motor with no curve of its own; a lead screw's η from its lead angle and",
    "a 0.15 nut, typical; the inertia ratio warns within 10% of 10:1 open loop (30 closed loop); the belt's pull",
    "against Gates' rating). On a slide off level (a Z axis, stood up or inclined), drives adds the weight of what",
    "moves along it itself (m·g·sinθ, with gravity the built root's -z): its line names it. friction= is the guides'",
    "drag alone, a force that replaces the bearings' own μ (LM8UU, rail carriages, else a printed bushing's 0.25):",
    "never add the weight to it, or it counts twice. mech.sag_ok(rod, slide) (both beam bounds against 0.1mm, a",
    "judgement); mech.lifts_ok(servo, follower) (half the stall, unverified). Each names its inputs and their sources,",
    "to 3 significant figures: aicad build --checks prints them. R1: supply=48 reads the motor's pull-out at its",
    "driver's supply in volts (a NEMA 23 needs it), force=30*N an external force on the slide (a stated cut, all of",
    "it along the slide; or a structure.Load at a cutter's tip), counter=35*N a counterbalance on a slide off level.",
    "A lead or ball screw (via=mech.LeadScrewPair(...), or mech.BallScrewPair(screw, nut, supports=, coupler=)) adds",
    "three results, its speed, thrust and holding: aicad help screws has the rules.",
    "",
    "A worked axis (aicad builds it in its tests):",
    *("  " + line if line else "" for line in BELT_EXAMPLE.splitlines()),
)


def belts_text() -> str:
    """The text of `aicad help belts` and of `aicad://reference/belts` (G2b; no trailing newline): declaring a belt,
    open and closed, senses, clamps, tensioners, belt_ok's rules with their sources, motion, sizing, a worked axis."""
    return "\n".join(_BELT_LINES)


# R1: `aicad help screws` (open core O5: the mech kit's page, was aicad.parts.help's)
def _unit_holes() -> list[str]:
    """The support units' holes, each unit's from its own spec (T12-I1: the page said M6 for all four), the
    units with the same hole together: `BK10 and BF10 an M6 (hole.clearance(M6, ...))`, wrapped as the page is."""
    made: dict = {}
    for name in ("BK10", "BF10", "FK10", "FF10"):
        spec = screw_data.END_SUPPORTS[name]
        hole = maker_holes(spec.screw, spec.hole_d, (spec.cbore_d, spec.cbore_h))
        made.setdefault((spec.screw.name, str(hole)), []).append(name)
    said = [f"{' and '.join(names)} an {screw} ({hole})" for (screw, hole), names in made.items()]
    text = ("Each takes its own screw, in the maker's counterbored hole: " + ", ".join(said[:-1]) + ", " + said[-1]
            + ". Ports base, axis, shoulder, screws, Holes holes.")
    return textwrap.wrap(text, 116, initial_indent="    ", subsequent_indent="    ", break_on_hyphens=False)


_SCREWS = (
    "aicad screws: ball and lead screw drives (aicad.kits.mech)",
    "",
    "The parts (each value sourced: aicad catalog sfu1204, aicad catalog bk10)",
    "  BallScrew(\"SFU1204\", length=450*mm): a rolled SFU (SFU1204, SFU1605, SFU1610, SFU2005: TBI's table, Hiwin's pitch",
    "    and root diameters, the lower published rating where makers differ), along +z from its floating end's tip. Its",
    "    ends are machined for the support units it names (BK10/BF10 on a 1204; fixed=\"FK10\", floating=\"FF10\", or",
    "    floating=None for a plain far end; journal=36*mm for a TBI or Hiwin clone's BK10). Ports bottom, float_shoulder,",
    "    shoulder, motor_tip, centre.",
    "  BallNut(\"SFU1204\"): DIN 69051 form B, six holes for its screw (Ø4.5: an M4 on a 1204); ports flange (its flange",
    "    under the table, the body through it: joint(self.table.nut_seat, self.nut.flange)) and screws, Holes holes.",
    "  EndSupport(\"BK10\"), (\"BF10\"), (\"FK10\"), (\"FF10\"): THK's units, a BK or FK fixed, a BF or FF supported. A block",
    "    unit's bore runs along +y at centre_h (22mm), a flange unit's along +z.",
    *_unit_holes(),
    "    joint(self.bk.shoulder, self.screw.shoulder) and joint(self.screw.float_shoulder, self.bf.shoulder).",
    "  Coupler(6.35*mm, 8*mm, kind=\"slit\"): Misumi's clamping slit (or \"oldham\", \"jaw\"), its rated torque and",
    "    stiffness; the 25mm class (2N·m) unless od=20*mm (1N·m). A hobby helical coupler is rated 1N·m (typical): under",
    "    a 23HS22-2804S's 1.26N·m holding torque.",
    "  Nema(23, model=\"23HS22-2804S\"): a NEMA 23 by model (23HS22-2804S, 23HS30-2804S, PKP268D28AA, PKP268D28M-L with",
    "    its brake, M-2222-3.0, M-2231-3.0). drives needs a model, or torque= and inertia= from your datasheet",
    "    (Nema(23, torque=..., inertia=...): the lower of Novanta's curves, typical); a plain Nema(23) has no torque.",
    "    Pull-out curves at 24, 45 and 75V: Novanta's for the two M- models (read by eye, about ±10%), their closest",
    "    twin's for the others (typical). Its flange holes take M4 (Ø5.0 ±0.25 clears no M5). Nema(...,",
    "    brake=1.5*N*m) a brake from your datasheet.",
    "",
    "The drive",
    "  from aicad.kits import mech  (a kit: not in from aicad import ...)",
    "  pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)",
    "  yield mech.drives_ok(self.motor, slide, via=pair, accel=1000*mm/s**2, speed=100*mm/s, supply=48, force=30*N)",
    "  It gives four results: drives(motor), drives(motor): speed, : thrust and : holding. The torque is the pull-out",
    "  at the highest curve at or under the supply (48V reads 45V's), past 1200rpm as 1/speed to 2400rpm. A ball screw",
    "  needs its supports: the speed result fails without them, naming supports=. The screw, nut, supports and coupler",
    "  may be a sub-assembly's exports (self.x.screw).",
    "  supply=48: the driver's supply in volts, a plain number. A NEMA 23 needs it (a supply under its 24V curve reads",
    "    none); a NEMA 17's curve is MOONS' 24V.",
    "  force=: an external force on the slide, a force (all of it along the slide) or a Load (its component along it):",
    "    the cut you design to (aicad help cutting). counter=: a counterbalance's lift along the slide (a gas strut,",
    "    a spring); a level slide has no weight to counter, so counter= there is refused.",
    "  speed: the screw's rpm against its critical speed (THK eq. 7, 0.8 in it, the supports' end fixity: BK fixed, BF",
    "    supported; over the span between them) and the DN limit of a rolled screw (TBI: Dm·n ≤ 50,000): an SFU1204",
    "    over a 450mm span fixed-supported 7,233rpm, its DN limit 4,082rpm. Over either fails.",
    "  thrust: the peak thrust against buckling (THK eq. 5, the fixed support to the farthest nut position) and the",
    "    root's yield: over fails; a stalled motor's thrust (2π·T·η1/l) against the fixed support's axial rating and",
    "    its holding torque against the coupler's rating warns stall-thrust (2.26N·m into a BK10: 3.2kN, over its",
    "    3.1kN: a driver current limit, a smaller motor, a larger screw and its unit: an SFU1605 on a BK12).",
    "  holding: an axis off level must hold when unpowered. A brake of at least twice the back-driving torque holds",
    "    it. So does the guides' friction, when its weight along the slide less counter= (either way) is within the",
    "    friction drives reads for the guides. So does a self-locking lead screw. Else it warns backdrives.",
    "    It falls: add a brake (Nema(..., brake=), or a braked model), or set counter= to its weight along the slide",
    "    where the guides' friction leaves a band to set it in. With no friction along the guides, or a band finer",
    "    than the weight's three figures, only a brake is named. A counterbalance over the weight by more than that",
    "    friction rises. A ball screw back-drives: η2 0.90 on a 1204; 3.5kg on it, about 20mN·m.",
    "  accuracy is reported, not checked: up to 0.05mm of play in a rolled 1204's nut and ±50µm per 300mm of lead",
    "    error (C7): firmware removes the play, not the lead error.",
    "  A lead screw (mech.LeadScrewPair(..., supports=, coupler=)) gives the same four; its supports are optional.",
)



def screws_text() -> str:
    """`aicad help screws` (no trailing newline)."""
    return "\n".join(_SCREWS)


_PLAIN_BEARINGS = (
    "Plain bearings (mech, aicad.kits.mech.plain_bearing): a journal in a pair of half shells in a housing bore, or",
    "in a bare bore.",
    "",
    "  shell = mech.BearingShellSpec(50*mm, 25*mm, 2*mm, wall_tol=Tolerance(-0.013*mm, -0.016*mm), crush=0.05*mm,",
    "                         lining=\"alsn20\", groove=4*mm, oil_hole=5*mm, oil_hole_at=45*deg, tang=True, wall_grades=3)",
    "    d the journal's nominal (the shell's bore as modelled), its width and wall; the wall made under nominal",
    "    (wall_tol, a Tolerance) leaves the oil clearance; wall_grades the colour-coded wall grades it comes in;",
    "    crush is ISO 6524's crush height; lining a material with a bearing_pressure (alsn20 35MPa, cupb24sn4",
    "    60MPa, snsb8cu4 15MPa, aluminium_a356 10MPa as a bare bore); oil_hole_at turns the hole from the crown",
    "    toward +x (to meet a feed off the crown); shell.plain() the lower shell; shell.tang_size the tang's.",
    "  self.upper = mech.BearingShell(shell)                    half a ring on +y round z, from z = 0 to width",
    "  self.lower = mech.BearingShell(shell.plain()).at(0*mm, 0*mm, 0*mm, turn=180*deg)",
    "    ports bore, back, bottom, top, split_a (+x), split_b (-x); bought, one BOM row each (its wall grades noted).",
    "  In the housing's build(): mech.tang_notch(self, \"notch\", shell, at=(x, y, z), turn=..., axis=...), the shell's",
    "    own placement: the notch its tang sits in (a tang with no notch is a parts-overlap clash).",
    "",
    "  In checks():",
    "  yield from mech.PlainBearing((self.upper, self.lower), journal=(self.crank, self.crank.main_1),",
    "                               housing=(self.block, self.block.main_1), load=18*kN, speed=4000*rpm,",
    "                               oil=\"SAE 10W-30\", oil_temp=100, min_film=1.5*um, hot=130).checks()",
    "  yield from mech.PlainBearing(None, d=26*mm, width=18*mm, journal=(self.cam, self.cam.journal_0),",
    "                               housing=(self.head, self.head.cam_bore_0), ...).checks()   # a bare bore",
    "  yield mech.oil_holes_ok(self)     each shell's oil hole meets a feed in its housing (half open, its centre open)",
    "    journal and housing: (part, feature) whose fit the part declares (self.fit(self.main_1, \"h4\", grades=3)),",
    "    an ISO 286 class (\"g5\", \"H6\") or a Tolerance (Tolerance.shaft(0*mm, -0.007*mm)), at the shells' d and",
    "    d + 2 wall. A bare bore (shells None) takes d=, width= and its running material lining= (else the housing",
    "    part's material, where it has a bearing_pressure).",
    "    oil clearance  the lined bore on the journal at their limits (fits.pair), against clearance=(0.0005, 0.001) of d.",
    "                   Graded parts (selective assembly): each journal grade with each bore grade, the wall grade",
    "                   that centres its clearance picked, the worst cell checked; the selection is in the note.",
    "    crush          the shell's crush less pi/2 x the bore's deviation, against crush=(0.0004, 0.0015) of the bore.",
    "    crush hot      with hot= (C): the least crush less pi/2 x (alpha_housing - alpha_steel) x (hot - 20C) x D,",
    "                   at least hot_crush= of D (0: the shell stays tight); the housing's material from housing=",
    "                   (part, feature), else housing_material=.",
    "    specific load  F / (d b) against the lining's bearing_pressure (allowable= overrides).",
    "    oil film       Sommerfeld's S = (R/c)^2 mu N / P and the short bearing's (Ocvirk) eccentricity at the least",
    "                   and the most clearance: h_min = c (1 - e), against min_film (Trumpler's 0.00508 + 0.00004 d",
    "                   mm unless given). Good to L/D about 1; one steady load at one speed (give the peak).",
    "    oil= a mech.Oil or a name in mech.OILS (SAE 30, SAE 40, SAE 5W-30, SAE 10W-30, SAE 15W-40, ISO VG 32, 46,",
    "    68: ASTM D341's Walther line through nu40 and nu100) with oil_temp= C; or viscosity= Pa s.",
    "  mech.fits_ok leaves a journal in its shells, and a shell's back in its bore, to the PlainBearing.",
    "  bearing.side_flow(3*bar) -> L/min the oil it passes out of its ends at that feed pressure (Shigley eq. 12-22",
    "    at the most clearance and the film's eccentricity there): what a pump must supply. A groove all the way",
    "    round gives two lands; a half groove or a hole is taken as a groove of no width, the upper bound.",
    "    mech.side_flow(r, c, land, feed, mu, e) the same for a journal of your own (mm, bar, Pa s).",
    "",
    "  End float: mech.ThrustSpec(inner, outer, thickness, thickness_tol=Tolerance(0*mm, -0.05*mm)),",
    "    mech.ThrustWasher(spec) (half a flat ring on +y, ports bottom and face);",
    "  yield from mech.EndFloat((30*mm, Tolerance(0.05*mm, 0*mm)), [(24.95*mm, Tolerance(0*mm, -0.05*mm)), WASHER,",
    "                           WASHER], band=(0.05*mm, 0.25*mm)).checks()",
    "    the space between the shaft's thrust faces over the stack between them (the web, the washers), worst case.",
)


def plain_bearings_text() -> str:
    """`aicad help journals` (no trailing newline)."""
    return "\n".join(_PLAIN_BEARINGS)


_CAMS = (
    "Cams (mech, aicad.kits.mech.cam_lift, camshaft, cam_drive): a lobe made from a lift curve, timed to a shaft's",
    "turn, lifting followers.",
    "",
    "  curve = mech.LiftCurve(17*mm, 8*mm, 110*deg, at=1*mm, ramp=(0.25*mm, 25*deg), closing=1.0, positive=0.25)",
    "    base circle radius, lift (ramps included), duration in CAM degrees at lift at= (0: seat to seat), a",
    "    constant-velocity ramp each side (or None), the closing flank's length over the opening's, the flank's share",
    "    under positive acceleration. Each flank a sin² positive pulse, then a sin² onset to a constant negative",
    "    acceleration through the nose (built from acceleration, as Norton's SCCA family): lift, velocity,",
    "    acceleration and jerk continuous but at the ramps' feet (a velocity step: the lash taken up).",
    "    curve.lift(θ), velocity(θ), acceleration(θ), jerk(θ): mm, per cam degree, θ from the nose;",
    "    duration_at(1*mm), event, opening, closing_length, peaks, min_radius, follower_acceleration(θ, speed).",
    "  lobe = mech.Lobe(curve, width=14*mm, z=20*mm, phase=90*deg, roller=None)",
    "    the outline: a flat follower's envelope (x = p cos ψ - p' sin ψ, y = p sin ψ + p' cos ψ, p = base + lift),",
    "    a concave flank refused (bad-cam); roller=r: the pitch curve offset by r, an undercut refused.",
    "  self.camshaft = mech.Camshaft([lobe, ...], d=20*mm, length=100*mm, journals=[(z, d, width)])",
    "  self.cam = mech.Cam(lobe, bore=10*mm)              one disc lobe (a pump's cam)",
    "    along its own +z; ports axis, front, back, face_<i> (a Cam: axis, face, bottom, top).",
    "",
    "  The motion, in build():",
    "  self.cams = mech.CamDrive(self.camshaft, [mech.CamFollower(self.valves[i], i, along=\"-z\", lash=0.2*mm,",
    "                            face=30*mm, spring=SPRING, installed=37*mm, rides=[self.head]) for i in ...],",
    "                            axis=\"+x\", origin=(0, 0, 80))",
    "  mech.tie(self.cams, to=self.cycle, ratio=0.5, phase=-20*deg)   timed to the crank: θ = 0.5 x crank - 20",
    "  self.cams.place()                                   the shaft turned, each follower at its lift",
    "    a follower's own origin where it meets the base circle, its own +z toward the cam; lift(θ - phase) on the",
    "    first follower's line, θ the shaft's own turn (range=, default 0 to 360deg, at=; tied: the crank's mapped).",
    "    cams.lift(i, θ), travel(i, θ), lobe_angle(i, θ), to(θ*deg); at a crank angle c: θ = cams.tie.value(c).",
    "  A follower inside a sub-assembly (the valves in a head) is placed by that sub-assembly's build(), from the",
    "    parent's param, where the drive stands it: lobe.reach(θ, lash=0.2*mm) is its own origin's distance from the",
    "    shaft's axis (the base circle out by the lift or the lash), the drive's own; place() is then refused, and",
    "    linkage-pose checks it when the drive is first used. A slider-crank's rod and slider likewise:",
    "    mech.slider_crank(crank_angle, crank=40*mm, rod=140*mm, along=(0, 1), throw=0*deg, offset=0*mm) gives",
    "    their (u, v, turn) in the linkage's plane.",
    "",
    "  In checks():",
    "  yield mech.turns_ok(self, self.cycle)               pistons and every drive tied to the crank swept",
    "    together (one coordinate, each cam at its tie's ratio and phase); [cycle, intake, exhaust] or intake alone",
    "    is the same sweep; a cam's axis need not lie along the crank's",
    "  yield from self.cams.checks(speed=6500*rpm, margin=1.2, allowable=1200*MPa, bind=0.5*mm, edge=1*mm)",
    "    follower acceleration  the peaks at the crank's speed through the tie (untied: the cam's own)",
    "    no float               the spring at every lift >= margin x the train's mass x its deceleration",
    "    coil bind              installed - (lift - lash) >= the spring's solid length + bind",
    "    contact stress         Hertz line contact at the nose and on the flanks, at rest and at speed",
    "    follower face          max |p'| within the flat face's radius less edge (a roller: its pressure angle)",
    "  self.port(\"cycle\", self.cycle); aicad render --animate cycle   the crank and every drive tied to it",
)


def cams_text() -> str:
    """`aicad help cams` (no trailing newline)."""
    return "\n".join(_CAMS)
