"""`aicad help gears` (G1 spec §3): the gear kit's reference, the text the
CLI prints and the MCP resource `aicad://reference/gears` serves. Pure
Python: never imports OCP or `aicad.kernel`."""

_LINES = (
    "aicad gears: involute spur and internal gears and planetary sets (aicad.kits.mech; from aicad.kits import mech)",
    "",
    "Start at the top",
    "  a gearbox (ring fixed, sun in, carrier out): GB = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60*mm)[0]",
    "    ranked tooth sets that fit, each with its numbers (print(opts)); explain=True also lists the rejected sets "
    "near the ratio and why",
    "    or mech.Planetary(sun=12, planet=15, ring=42, module=1.5*mm, planets=3): validated; a small fault is repaired "
    "and GB.changes says what",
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
    "  yield from GB.checks()   analytic, milliseconds: undercut, top land, module, contact ratio (under 1.2 fails, "
    "under 1.3 warns), ring shift, coaxial, assembly, neighbour",
    "  yield mech.meshes(self.sun, self.planets, GB.sun_planet)   distance() of each pair is the flank gap within "
    "0.02mm, else gear-mesh-gap: misplaced or misphased",
    "  yield mech.turns(self, GB, sun=self.sun, planets=self.planets, ring=self.ring)   the solids moved rigidly to 5 "
    "crank angles over one mesh period; a touch is gear-interference, naming the angle and pair",
    "",
    "Refusals (bad-gear, at the line) and their fixes",
    "  undercut at an explicit shift: shift=\"auto\", or more teeth",
    "  pointed teeth (top land 0 or less): less shift, a smaller addendum, more teeth; pointed only after the "
    "project's backlash: the sketch's refusal names the most backlash that keeps a tip",
    "  a Mesh of different modules or pressure angles, a ring as a, a ring no larger than its mate",
    "  counts that are not a planetary set: the ring is repaired to sun + 2·planet, or the sun by a tooth or two for "
    "(sun + ring)/planets; otherwise the nearest valid sets are listed",
    "  options() with no survivor: the nearest rejected sets with their reasons, and the fix for those reasons: a top "
    "land wants a wider fits_in (a larger module), less backlash or a smaller nozzle; a rim, a wider fits_in or a "
    "smaller module",
    "",
    "Printing (designing-for-fdm, Gears): print gears flat; a D-shaft bore, not a round press fit; planets slide in "
    "axially; raise gear_backlash if they bind",
)


def gears_text() -> str:
    """The text of `aicad help gears` and of `aicad://reference/gears` (no trailing newline): the kit's layers,
    from `Planetary.options` down to `gear_sketch`, its conventions, its checks and its refusals with their fixes."""
    return "\n".join(_LINES)
