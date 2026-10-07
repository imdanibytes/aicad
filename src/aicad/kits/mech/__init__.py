"""The mechanism kit (G1 spec §2): involute spur gears, external and internal.

A gear starts as a value, `GearSpec` (§2.1): teeth, module, pressure angle,
profile shift (`"auto"` avoids undercut), backlash (the project's `[fits]
gear_backlash` unless given) and KHK's dimensions. Every geometry, placement
and check reads that one spec, so they cannot drift apart. A spec refused
at its line is `bad-gear`, naming the fix (`GearError`).

    from aicad.kits import mech

    sun = mech.GearSpec(12, 1.5 * mm)          # shift="auto": 0.30, no undercut
    sun.pitch_d, sun.tip_d, sun.top_land       # Quantities

    def checks(self):
        yield from sun.checks()                  # no undercut, top land, module on FDM

Tooth profiles (§2.2) are path sketches, each flank one involute spline:

    ring = mech.GearSpec(42, 1.5 * mm, internal=True)
    teeth = Extrude(mech.gear_sketch(sun), 8 * mm)                # tooth k at 360k/z deg, tooth 0 on +u
    hole = Extrude(mech.ring_sketch(ring).on(disc.end), cut=True) # the ring's toothed hole, space 0 on +u

A pair (§2.3) is a `Mesh`: the centre distance (with the shifts), the
working pressure angle, ratio, contact ratio, flank gap, where b goes so the
teeth interlock, and the pair's checks:

    mesh = mech.Mesh(sun, planet)              # b may be a ring: an internal pair
    self.sun = Sun().at(0 * mm, 0 * mm, turn=self.crank)        # Sun, Planet: Parts of Extrude(gear_sketch(spec), w)
    self.planet = Planet().at(mesh.pose_b(angle_a=self.crank, at=30 * deg))
    yield from mesh.checks()                     # both gears' checks, then the pair's

A gearbox starts at `Planetary` (§2.4): `options()` picks valid tooth sets
for a ratio, ranked, each explaining itself (`explain=True` lists the sets
refused, with why); explicit counts are validated, a small fault repaired
and said (`changes`), and the poses at any carrier turn come from Willis's
equation (the ring fixed, the sun the input, the carrier the output):

    opts = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm)
    gb = opts[0]                                 # or mech.Planetary(sun=15, planet=18, ring=51, module=1*mm, planets=3)
    self.sun = Sun().at(gb.sun_pose(self.crank))
    self.planets = Planet().at_each(gb.planet_poses(self.crank))
    yield from gb.checks()

The built gearbox proves itself (§2.6): `meshes` measures each meshing pair's
gap against the mesh's flank gap (`gear-mesh-gap`), and `turns` moves the
evaluated gears rigidly through one mesh period and fails where two touch
(`gear-interference`), naming the crank and the pair:

    yield mech.meshes(self.sun, self.planets, gb.sun_planet)
    yield mech.meshes(self.planets, self.ring, gb.planet_ring)
    yield mech.turns(self, gb, sun=self.sun, planets=self.planets, ring=self.ring, steps=5)

Ready-made parts (§2.5) for a plain gear: `SpurGear(spec, width, bore=None)`
(a bore: a diameter, or `Sketch.d_shape(...)` for a D-shaft) and
`RingGear(spec, width, rim_d)`, with ports `bottom`, `top` and `axis`:

    self.sun = mech.SpurGear(gb.sun, 6 * mm, bore=5 * mm).at(gb.sun_pose(self.crank))
    self.ring = mech.RingGear(gb.ring, 6 * mm, gb.rim_d).at(gb.ring_pose())

`aicad help gears` (`gears_text()`, the MCP resource
`aicad://reference/gears`) is the kit's reference; examples/gearbox the
whole planetary gearbox.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.kits.mech.checks import meshes, turns
from aicad.kits.mech.help import gears_text
from aicad.kits.mech.mesh import Mesh, planar_motion
from aicad.kits.mech.parts import RingGear, SpurGear
from aicad.kits.mech.planetary import MODULES, Options, Planetary, Rejected
from aicad.kits.mech.spec import GearError, GearSpec, check_of, inv, inv_inverse
from aicad.kits.mech.tooth import flank_start, gear_sketch, ring_sketch

__all__ = ["GearError", "GearSpec", "MODULES", "Mesh", "Options", "Planetary", "Rejected", "RingGear", "SpurGear",
           "check_of", "flank_start", "gear_sketch", "gears_text", "inv", "inv_inverse", "meshes", "planar_motion",
           "ring_sketch", "turns"]
