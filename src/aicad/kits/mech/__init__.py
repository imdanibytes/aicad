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
        yield from sun.checks(part=self.sun)     # no undercut, top land, module on an FDM gear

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
    yield from mesh.checks(parts=(self.sun, self.planet))  # each gear's checks by its process, then the pair's

A spec, a mesh or a set is a value, not a part: its checks read the process each gear is made by from its
part (`part=`, `parts=`), or take it as `process=` (a kind, or one per gear), and refuse a call naming neither,
never assuming the project's process.

A gearbox starts at `Planetary` (§2.4): `options()` picks valid tooth sets
for a ratio, ranked, each explaining itself (`explain=True` lists the sets
refused, with why); explicit counts are validated, a small fault repaired
and said (`changes`), and the poses at any carrier turn come from Willis's
equation (the ring fixed, the sun the input, the carrier the output):

    opts = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, process="fdm")  # the gears' process
    gb = opts[0]                                 # or mech.Planetary(sun=15, planet=18, ring=51, module=1*mm, planets=3)
    self.sun = Sun().at(gb.sun_pose(self.crank))
    self.planets = Planet().at_each(gb.planet_poses(self.crank))
    yield from gb.checks(parts=(self.sun, self.planets, self.ring))

The built gearbox proves itself (§2.6): `meshes` measures each meshing pair's
gap against the mesh's flank gap (`gear-mesh-gap`), and `turns` moves the
evaluated gears rigidly through one mesh period and fails where two touch
(`gear-interference`), naming the crank and the pair:

    yield mech.meshes_ok(self.sun, self.planets, gb.sun_planet)
    yield mech.meshes_ok(self.planets, self.ring, gb.planet_ring)
    yield mech.turns_ok(self, gb, sun=self.sun, planets=self.planets, ring=self.ring, steps=5)

Ready-made parts (§2.5) for a plain gear: `SpurGear(spec, width, bore=None)`
(a bore: a diameter, or `Sketch.d_shape(...)` for a D-shaft) and
`RingGear(spec, width, rim_d)`, with ports `bottom`, `top` and `axis`:

    self.sun = mech.SpurGear(gb.sun, 6 * mm, bore=5 * mm).at(gb.sun_pose(self.crank))
    self.ring = mech.RingGear(gb.ring, 6 * mm, gb.rim_d).at(gb.ring_pose())

A worm pair (G2a §3.2) is `mech.WormPair(module=1.5*mm, starts=1,
wheel_teeth=30, worm_d=14*mm)` (the worm's axial module; or lead_angle=):
ratio, lead angle, lead, centre distance, self-locking, the wheel a helical
GearSpec; `mech.Worm(pair, length).on(pair.worm_frame(), turn=a)`,
`mech.WormWheel(pair, width).at(pair.pose_wheel(a))`:

    self.axis = pair.worm_frame()
    self.worm = mech.Worm(pair, 30 * mm).on(self.axis, turn=self.crank)
    self.wheel = mech.WormWheel(pair, 8 * mm).at(pair.pose_wheel(self.crank))
    yield from pair.checks(parts=(self.worm, self.wheel))
    yield mech.meshes_ok(self.worm, self.wheel, pair)

A rack (G2a §3.3): `mech.Rack(pinion_spec, length, height, segments=1)`,
placed `.at(mesh.pose_b(angle_a, at))` with `mesh =
mech.Mesh(pinion_spec, mech.RackSpec.of(pinion_spec))`:
`mesh.travel_per_turn` is π·m·z.

    mesh = mech.Mesh(PINION, mech.RackSpec.of(PINION))
    self.pinion = mech.SpurGear(PINION, 8 * mm).at(0 * mm, 0 * mm, 0 * mm, turn=self.crank)
    self.rack = mech.Rack(PINION, 120 * mm, 10 * mm).at(mesh.pose_b(angle_a=self.crank, at=-90 * deg))
    yield from mesh.checks(parts=(self.pinion, self.rack))
    yield mech.meshes_ok(self.pinion, self.rack, mesh)

Proving a pair or a train over its motion (G2a §3.4): `mech.turns_ok(self.a,
self.b, mesh)` (a gear pair, a rack pair, a worm pair) and
`mech.turns_ok(self, train)`, `train = mech.Train([(drive, self.worm,
self.wheel), (rack, self.pinion, self.rack, -90*deg)],
same_shaft=[(self.wheel, self.pinion, 6*mm)])`: `train.ratio`,
`train.poses(train.input_at(self.rack, x))` (positions: the rack's origin
at x), `train.motion(member, a)` and `train.input_for(member, change)`
(changes, as `over=` takes; a given `over` is sampled at both ends);
`carried=[(self.carriage, self.rack)]` moves parts fixed to a member with
it. A pair that parts as it moves (a rack run off its end) fails
`gear-mesh-gap`.

Slides and lead screws (D1 spec §4), one more motion kind: `mech.Slide(
self.carriage, along="+z", range=(0*mm, 60*mm), carried=[self.bearings],
rides=[self.rods, self.screw])` is swept over its range by `mech.turns_ok(self,
slide)` and moved for `reach(..., at=slide.to(60*mm))`;
`mech.LeadScrewPair(self.screw, self.nut)` is a `Train` link (travel = lead x
turns), `mech.turns_ok(self, train, over=60*mm)` its nut's stroke. A stroke is
swept continuously: between samples the kernel bisects until the parts are
proved apart. `mech.Rack.for_stroke(spec, stroke, pinion)` sizes a rack.

Belts (G2b spec §2) are declared, not drawn: `mech.Belt(wraps, ends=...)`
names the pulleys and idlers in order along the belt, each with the sense
the belt goes round it, and its two clamps' frames (or `closed=True` for a
loop). Assigned in an Assembly's build(), it is a child part: once the
assembly has placed its other children, the kernel solves its path at the
pitch line in the first wrap's belt plane (tangent spans, each wrap's arc
and teeth in mesh, the length to cut) and sweeps its band along it. A
stack of bearings is a smooth idler: `mech.IdlerStack([self.b1, self.b2])`. A
belt that cannot be solved is `bad-belt` at its line (`BeltError`):

    self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                          ends=(self.carriage.clamp_a, self.carriage.clamp_b), width=6 * mm)

`mech.belt_ok(belt, slide=None)` yields one check per Gates rule the belt
keeps (`belt_checks.RULES`: teeth in mesh, wrap, smallest pulley, idlers,
faces, clamps, spans along the slide, length, tensioner, tension, frame), each
sourced: an error where a rule protects function, a warning (an allowable
code: `belt-mesh`, `belt-idler`, `belt-face`, `belt-tensioner`) where it
protects quiet running, info for the tension targets. A warning flags its
belt, so `self.allow("belt-idler", on=self.belt, reason=...)` covers that
belt's alone. A belt's end may be a
`mech.belt_clamp` slot's port:

    yield from mech.belt_ok(self.belt, slide=y_slide)

The engineering checks (G2b spec §3) read the moved masses from the model
(`mass(part)` and `part.mass` inside `checks()`) and record every input with
its provenance: `mech.drives_ok` sizes a stepper for its load (Oriental Motor's
chain, MOONS' pull-out, the inertia ratio, the belt's pull, racking info),
`mech.sag_ok` a guide rod's deflection, `mech.lifts_ok` a servo's pen lift
(warnings `inertia-ratio`, `rod-sag`, `servo-preload`):

    yield mech.drives_ok(self.y_motor, y_train, accel=2000 * mm / s**2, speed=200 * mm / s)
    yield mech.sag_ok(self.y_rods[0], y_slide)
    yield mech.lifts_ok(self.servo, 30 * g, arm=12 * mm)

A rotating link and two slides together (G2b spec §4): `mech.Swing(self.horn,
about=self.servo.shaft, range=(0*deg, 30*deg))` turns a part about a frame or
datum port's axis, and `mech.Follower(self.sleeve, along="+z",
rides_on=swing)` rises on it (up, against the built root's -z, whichever
way along points) and falls back; `mech.turns_ok(self, [swing, pen])` sweeps
the swing over its range, the follower solved at each angle (checked at the
steps), its travel in the pass message; `swing.to(30*deg)` is a pose for
`reach(..., at=)`. `mech.turns_ok(self, [slide_x, slide_y])` sweeps each pair
along the motion it has relative to the other: one slide's line, or (a
carriage riding a gantry against a still part) the rectangle: each slide
over its range on the pair's own lines of the other (spaced under the two
parts' combined width across it) and where the other is built, so it
finds whatever a sweep of either slide alone finds, in either order:

    lift = mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), rides=[self.servo])
    pen = mech.Follower(self.sleeve, along="+z", rides_on=lift, carried=[self.pen])
    yield mech.turns_ok(self, [lift, pen])
    yield mech.turns_ok(self, [x_slide, y_slide])

Three axes and the tool (R1 spec §4): `mech.turns_ok(self, [x, y, z])` sweeps
any number of slides, each pair along the motion it has relative to the
other; a pair several of them move, along each of those in turn, on the
others' lines and where they are built (as two slides are: the list's
order changes only which failure is named first). A box takes slides
square to each other, or along one line: two carriages on one rail are
swept along their travel relative to each other (their ranges summed);
a slide at another angle is refused. A pair that never meets says how
near its boxes come;
`allow=[(cutter, spoilboard, 2*mm)]` lets a cutter (a part with a
`tip` port) into a sacrificial part that deep along its tip.
`mech.covers_ok(tip, area, by=[x, y, z])` (every slide that moves the tip, Z
included) says whether a tip reaches all of a face port (or two `xyz`
corners) over the slides' ranges, naming the shortfall on each side; a tip
that never gets to the area's plane fails, naming the Z range that takes it
there, or the slide to add to by= (a router's Z) when none of them moves it
toward the plane:

    yield mech.turns_ok(self, [x, y, z], allow=[(self.z.cutter, self.y.spoilboard, 2 * mm)])
    yield mech.covers_ok(self.z.cutter.tip, self.y.spoilboard.top, by=[x, y, z])

A limit switch at a slide's end (W3): `mech.trips_ok(self.x_switch, slide, "high", speed=100*mm/s,
accel=1000*mm/s**2, homing=cnc.GRBL)` (the controller's homing, the CNC kit's) measures where it trips on the slide's scale (the actuator's depression along its contact
line), the hard stop past it (the stroke sweep), its trip tolerance (the host its screws go into), and holds the
four rules: no false trip inside the travel, trips in time to stop before the hard stop, not crushed (a head-on
lever within 90% of its overtravel; a roller on a dog's flat at least t + d long; a sensor within its assured gap),
and the pull-off clears its release band. `turns` leaves the switch's actuator to it (its case stays checked):

    yield mech.trips_ok(self.x_switch, self.x.travel, "low", speed=Stage.speed, accel=Stage.accel,
                        homing=cnc.GRBL)

Load capacity (the helical reducer): `mech.Rating(mesh, torque=, speed=, width=)` rates a pair to ISO
6336 (pitting and each gear's root bending as safety factors; the forces at the mesh; `torque_b` and `speed_b` for
the next stage); `mech.ShaftLoads.of(self, self.shaft, train=, ratings=, bearings=[part, part])` reads a shaft's gears
(their places along it, toward their mates, its turning sense), bearings and steps from the model and solves its
bearing reactions, thrust included, checking each bearing's L10 life (ISO 281) and static safety, DIN 743's
strength at its notches, its slope, deflection and twist (`mech.ShaftLoads(gears=[(rating, "a", z, toward)],
bearings=[(z, spec), (z, spec)], speed=, steps=)` the same typed); `mech.Train(..., frame=)` lays a train in a
frame of the assembly (`train.place(poses)`); and `mech.parallel_key(d)` is DIN 6885-1's key for a shaft,
`mech.key_checks(d, torque, length)` its pressure:

    R1 = mech.Rating(STAGE1, torque=4.97 * N * m, speed=1440 * rpm, width=20 * mm)
    yield from R1.checks()
    yield from mech.ShaftLoads.of(self, self.input, train=self.train(), ratings=[R1],
                             bearings=[self.bearing_a, self.bearing_b]).checks()

A planetary stage's strength: `GB.rating(torque=, speed=, width=)` (`mech.PlanetaryRating`) rates both meshes at the
busiest planet, and gives the torque on the carrier and the ring and each planet's bearing load.

Power lost: `mech.MeshLoss(mesh, torque=, speed=, width=, oil=, oil_temp=)` is a spur pair's from its load, speed and
oil (sliding, rolling, windage; `power`, `least` to `most`, `efficiency`), `mech.BearingLoss(kind, ...)` a rolling
bearing's, and `mech.PlanetaryLoss(sun_planet, planet_ring, planets=, ...)` a whole stage's with its ring held.

Planar linkages (the folding chair): `mech.Linkage(ground, pins, drive=, range=, at=, normal=)` joins links (parts
or sub-assemblies at any depth below the assembly whose build() makes it, built at drive 0 in their own frames; a
nested one placed by its own sub-assembly where the solve stands it, from the parent's param (a slider-crank's rod and
slider by `mech.slider_crank(at, crank=, rod=, along=, throw=, offset=)`, a follower by `lobe.reach(θ, lash=)`),
checked: `linkage-pose`) by `mech.LinkPin(name, a, pa, b, pb, d=, bolt=)`s (and
`slides=[mech.LinkSlide(name, a, pa, b, pb, along=)]`: a piston in its bore, a slider-crank) into closed loops
with one degree of freedom, solves every link's pose at any drive angle (Newton's method, followed from 0 so it keeps
to its branch; a toggle or a loop that will not close is `bad-linkage` at the angle), places them
(`lk.place()`), and is one more motion: `mech.turns_ok(self, lk)` sweeps every pair of links over the range,
`self.port("folding", lk)` exports it, `aicad render --animate folding` draws it. A linkage grounded on a link of
another (a lamp's upper arm on its elbow block) is placed on it as built (place the outer first) and rides it, and
`mech.turns_ok(self, [lower, upper])` sweeps the two together, as one check (any mix of slides, swings and
linkages, a failure naming every coordinate's value). `mech.stands_ok(lk, loads=[mech.Push
(...)], feet=[...], stops=[mech.Stop(...)])` is its statics at one pose, with each link's own weight and each load
split between the two side frames by its lever: held, each stop pushing, on its feet, the feet's grip, each link's
tubes in bending and buckling, its cross rails, a canvas's pull (`mech.Sling`) and each pin in shear, in bearing and
tear-out on its tubes' walls, their shear beside it, and in bearing on its plate tabs, the tab's e1 read along the
pin's force (EN 1993-1-8 Tables 3.3, 3.4; `aicad.kits.mech.linkage`, `stands`):

    yield mech.turns_ok(self, self.lk)
    yield from mech.stands_ok(self.lk, loads=[mech.Push(self.seat, (280, 447), (0 * N, -1300 * N))],
                           feet=[(self.front, (414, 0)), (self.rear, (-21, 0))],
                           stops=[mech.Stop(self.rear, (412, 419), self.seat, (0, 1))], name="seat 1300N")

Fits (hardware-fits §1): a part declares a diameter's ISO 286 class, `self.fit(self.seat_a, "k6")`, and
`mech.fits_ok(self)` reads each against its mate by coaxial touch (a bearing's rings by ISO 492, a bore's class),
naming the fit's kind; `mech.keyseat(self, "key", d=, z0=, z1=)` mills DIN 6885-1's keyseat (`aicad.kits.mech.fits`).

A linkage is designed as well as checked (mechanisms round two, `aicad.kits.mech.synthesis`, `holding`):
`mech.Linkage.synthesise(turns=[(0*deg, 0*deg), (86.6*deg, 98.8*deg)], input=A, output=B, pin=mech.Along(p, q),
centre=box, avoid=[mech.Avoid("ground", p, q, 50*mm, of="b1")])` finds four-bars through two or three positions
(function generation; `poses=`, `pins=`, `centres=` for motion generation: Burmester's construction over a grid),
each run through its motion and ranked by its least transmission angle, then clearance (`.best.a1`, `.best.b1`,
`.text()`). `Linkage(catches=[mech.Catch(name, a, pa, b, at=, normal=, parts=[...])])` says what holds it at an end
(a stop with `normal=`, else a latch); `yield from mech.catches_ok(self, lk)` checks each seats there, sweeps clear
elsewhere and holds its way; `mech.folds_ok(self, lk, at=, thickness=)` reads the folded bundle's thickness across the
frame; `mech.transmission_ok(lk, "d", between=("c", "b"), least=30*deg)` the least transmission angle over the range.

Cams (the engine, `aicad.kits.mech.cam_lift`, `camshaft`, `cam_drive`): `mech.LiftCurve(base, lift, duration,
at=1*mm, ramp=(0.25*mm, 25*deg))` is a lift curve (sin² positive pulse, a long low negative region through the nose,
constant-velocity ramps; lift, velocity, acceleration and jerk continuous but at the ramps' feet), `lift(θ)`,
`velocity(θ)`, `acceleration(θ)` per cam degree; `mech.Lobe(curve, width=, z=, phase=, roller=None)` a lobe whose
outline is the flat follower's envelope (or a roller's pitch curve offset), a concave flank refused; `mech.Camshaft(
lobes, d=, length=, journals=)` and `mech.Cam(lobe, bore=)` the parts; `mech.CamDrive(shaft, [mech.CamFollower(part,
lobe, along=, lash=, face=, spring=, installed=)], axis=, origin=)` the motion, its coordinate the shaft's own turn
(`place()`, `to(θ)`, `turns_ok`, `render --animate`), timed to a crank by a tie (`mech.tie(cams, to=cycle, ratio=0.5,
phase=timing)`: swept and animated with its whole tied family), and `cams.checks(speed=)` its followers'
acceleration, no float, coil bind, Hertz contact and face width at the crank's speed:

    yield mech.turns_ok(self, self.cycle)                 # or [self.cycle, self.intake, self.exhaust]: one sweep
    yield from self.cams.checks(speed=6500 * rpm)

Ties (one motion state, W2, `aicad.kits.mech.tie`): `mech.tie(driven, to=driver, ratio=1.0, phase=0)` makes a
motion's coordinate `ratio * driver + phase` (phase in the driven unit; a ratio is given across units), recorded as
`driver.ties` and `driven.tie`. Any `Slide`, `Swing`, `Linkage` or `CamDrive` ties; a `Spin`, a train, a gear pair or
a follower is refused. The driven motion is built where the tie puts it and runs the driver's range mapped (a slide
within its own); `mech.Swing(part, about=, range=None)` is a part turned at a ratio, its range its tie's.
`aicad.mechanism.Mech` closes over ties: one free coordinate per family, each tied motion moved with it, and `to()`
moves the whole family (refused, `bad-tie`: twice, a cycle, after a check read either motion, after `place()`):

    mech.tie(self.outer_rotor_turn, to=self.cycle, ratio=8 / 9)
    mech.tie(self.feed, to=self.screw_turn, ratio=5 / 360)              # mm per deg: a slide on a screw

Spaces and events (one motion state, W2 spec §2.5, `aicad.kits.mech.spaces`, `events`): `mech.poses_ok(self,
motions, at=[{self.shoulder: 90*deg, self.elbow: -90*deg}], names=["reach"])` reads named poses of several motions
(tied ones through their ties), each a static clash check of every pair `turns_ok` would sweep; `mech.grid_ok(self,
[self.shoulder, self.elbow], lines=4)` reads every point of a grid of their free coordinates (both ends, 4 intervals
and where each is built), the cheap look where a mixed `turns_ok` sweeps each line continuously. `mech.Space(params=
{...}, where=filter)` is a discrete product of params, and `mech.every_ok(name, space, test, expect="one", margin=,
what="key", heavy=)` reads an analytic `test(config)` (a margin, or a bool) over every configuration, the count passing
held to `expect` ("one", "all", "none" or a number), each failing margin past `-margin=` and each passing one past
`clear=` (in the test's unit), naming the closest failing configuration (`space.scan(test)` reads the same margins); `heavy=` (a function of a configuration to a part) builds the configurations nearest the
boundary at the heavy level and reads them for overlapping parts. `mech.event(name, motion, part, along=, reaches=)`
is where along a motion a part's origin (or a port's) first reaches a place (or a frame port's plane: `reaches=
self.housing.ramp_top`), found by bisection, and `mech.before_ok(a, b, margin=)` holds one event before another,
beyond the bisection's error:

    yield mech.grid_ok(self, [self.shoulder, self.elbow], lines=4)
    yield mech.every_ok("only the true key opens", KEYS, opens_by, expect="one", margin=0.1 * mm, clear=0.05 * mm,
                        what="key")
    yield mech.before_ok(mech.event("clamp", self.turn, self.inner.clamp_edge, along=n, reaches=0 * mm),
                         mech.event("fence", self.turn, self.inner.fence_edge, along=m, reaches=0 * mm))

A split housing bored together (plan rev 2 item 10): `mech.split_bore(self.base, self.cap, start=, end=, d=, fit=)`
bores one bar through two parts bolted together, split through its axis, so the two half-bores are one cylinder;
their hole tables and drawings call each half out with its fit, "bored with cap bolted on", and
`mech.split_bores_ok(self)` proves the split passes through the axis (`aicad.kits.mech.split`):

    self.seat = mech.split_bore(self.base, self.cap, start=(0 * mm, -20 * mm, 25 * mm),
                                end=(0 * mm, 20 * mm, 25 * mm), d=47 * mm, fit="H7")
    yield from mech.split_bores_ok(self)

`aicad help gears` (`gears_text()`, the MCP resource
`aicad://reference/gears`) is the kit's reference; examples/gearbox the
whole planetary gearbox.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.analysis.facets import Reader
from aicad.kit import Kit, register
# the kit's catalogue first (bought motion parts, open core O5): the kit's own modules build on it
from aicad.kits.mech.catalogue import data as _data, drive_data, screw_data  # noqa: F401 (the data modules)
from aicad.kits.mech.catalogue.data import *  # noqa: F403 (motors, couplers, lead screws, rods, bearings, rails)
from aicad.kits.mech.catalogue.drive_data import *  # noqa: F403 (GT2 pulleys, idlers, belts, servos, the sizing data)
from aicad.kits.mech.catalogue.screw_data import *  # noqa: F403 (ball screws, nuts, support units)
from aicad.kits.mech.catalogue.dc_motor_data import BLF42_01, BLF42_02, BLF42_03, DC_MOTORS, DcMotorSpec
from aicad.kits.mech.catalogue.ballscrews import BallNut, BallScrew, EndSupport
from aicad.kits.mech.catalogue.dc_motors import DcMotor, dc_motor
from aicad.kits.mech.catalogue.drives import Idler, Pulley
from aicad.kits.mech.catalogue.linear import BearingBlock, Carriage, LinearBearing, Rail, Rod, ShaftSupport
from aicad.kits.mech.catalogue.motors import Coupler, Nema
from aicad.kits.mech.catalogue.rotary import BallBearing, PillowBlock
from aicad.kits.mech.catalogue.screws import FlangeNut, LeadScrew
from aicad.kits.mech.catalogue.servos import Servo, ServoHorn
from aicad.kits.mech import belt_checks, mech_kinds, mech_materials, mech_traits
from aicad.kits.mech.belt import Belt, BeltError, IdlerStack
from aicad.kits.mech.belt_checks import belt_ok
from aicad.kits.mech.belt_clamp import CLAMP_DEPTH, CLAMP_PLAIN, belt_clamp, clamp_pitch_offset
from aicad.kits.mech.cam_drive import CamDrive, CamFollower
from aicad.kits.mech.cam_lift import CamError, LiftCurve
from aicad.kits.mech.camshaft import Cam, Camshaft, CamshaftSpec, Lobe
from aicad.kits.mech.checks import meshes_ok, turns_ok
from aicad.kits.mech.covers import covers_ok
from aicad.kits.mech.fits import FitsOk, KeySeat, fits_ok, keyseat
from aicad.kits.mech.help import belts_text, gears_text
from aicad.kits.mech.linkage import Catch, Linkage, LinkageError, LinkPin, LinkSlide
from aicad.kits.mech.holding import Folds, folds_ok, catches_ok, transmission_ok
from aicad.kits.mech.stands import Push, Sling, Stop, stands_ok
from aicad.kits.mech.synthesis import Along, Avoid, FourBar, Synthesis, synthesise
from aicad.kits.mech.mesh import Mesh, planar_motion
from aicad.kits.mech.parts import Rack, RackPiece, RingGear, SpurGear, Worm, WormWheel
from aicad.kits.mech.planetary import MODULES, Options, Planetary, Rejected
from aicad.kits.mech.rack import RackSpec
from aicad.kits.mech.gear_loss import BearingLoss, MeshLoss, PlanetaryLoss
from aicad.kits.mech.rating import (GEAR_MATERIALS, PARALLEL_KEYS, GearMaterial, Key, ParallelKey, PlanetaryRating,
                                     Rating, ShaftLoads, key_checks, parallel_key)
from aicad.kits.mech.shaft_strength import SHAFT_STEELS, ShaftSteel
from aicad.kits.mech.sizing import drives_ok, lifts_ok, sag_ok
from aicad.kits.mech.balance import BalanceOk, DrivesAny, FanLaw, balance_ok
from aicad.kits.mech.slide import BallScrewPair, LeadScrewPair, Slide
from aicad.kits.mech.spring import CoilSpring, CompressionSpring, SpringError
from aicad.kits.mech.plain_bearing import (OILS, BearingShell, EndFloat, Film, Oil, PlainBearing, PlainBearingError,
                                           BearingShellSpec, OilHolesOk, ThrustSpec, ThrustWasher, oil_holes_ok,
                                           side_flow, tang_notch)
from aicad.kits.mech.extension import ExtensionSpec, ExtensionSpring, SpringBetween, SpringsOk, springs_ok
from aicad.kits.mech.split import BoringBar, SplitBore, split_bore, split_bores_ok
from aicad.kits.mech.spec import GearError, GearSpec, inv, inv_inverse
from aicad.kits.mech.slider_crank import SliderCrank, slider_crank
from aicad.kits.mech.spin import Spin
from aicad.kits.mech.spaces import Every, EveryHeavy, Poses, Space, every_ok, grid_ok, poses_ok
from aicad.kits.mech.events import Before, Event, before_ok, event
from aicad.kits.mech.swing import Follower, Swing
from aicad.kits.mech.tie import MotionTie, TieError, tie
from aicad.kits.mech.tooth import flank_start, gear_sketch, ring_sketch
from aicad.kits.mech.train import Train
from aicad.kits.mech.trips import Trips, trips_ok
from aicad.kits.mech.worm import WormPair, WormSpec

__all__ = ["Cam", "CamDrive", "CamError", "CamFollower", "Camshaft", "CamshaftSpec", "LiftCurve", "Lobe", "BalanceOk", "DrivesAny", "FanLaw", "balance_ok", "Catch", "Folds", "folds_ok", "catches_ok", "transmission_ok", "Along", "Avoid", "FourBar", "Synthesis", "synthesise", "CoilSpring", "CompressionSpring", "SpringError", "OILS", "BearingShell", "EndFloat", "Film", "Oil",
           "PlainBearing", "PlainBearingError", "BearingShellSpec", "OilHolesOk", "oil_holes_ok", "tang_notch", "side_flow", "ThrustSpec", "ThrustWasher", "ExtensionSpec", "ExtensionSpring", "SpringBetween", "SpringsOk", "springs_ok", "BallScrewPair", "Belt", "BeltError", "Follower", "GEAR_MATERIALS", "GearError", "GearMaterial",
           "BearingLoss", "GearSpec", "IdlerStack", "MeshLoss", "PlanetaryLoss", "Key", "PARALLEL_KEYS", "ParallelKey", "PlanetaryRating", "Rating", "SHAFT_STEELS", "ShaftLoads", "ShaftSteel",
           "key_checks",
           "parallel_key", "LeadScrewPair", "Linkage", "LinkageError", "MODULES", "Mesh", "Options", "LinkPin", "LinkSlide", "Planetary", "Push", "Rack", "RackPiece", "RackSpec",
           "Rejected", "RingGear", "Sling", "Slide", "SliderCrank", "slider_crank",
           "SpurGear", "Spin", "Stop", "Swing", "MotionTie", "TieError", "tie", "Train", "Worm", "WormPair", "WormSpec", "WormWheel", "belt_checks", "belt_ok",
           "CLAMP_DEPTH", "CLAMP_PLAIN", "belt_clamp", "belts_text", "clamp_pitch_offset", "covers_ok", "drives_ok", "flank_start", "gear_sketch", "gears_text", "inv",
           "inv_inverse", "lifts_ok", "meshes_ok", "planar_motion", "ring_sketch", "sag_ok", "stands_ok", "trips_ok", "Trips",
           "turns_ok", "Every", "EveryHeavy", "Poses", "Space", "every_ok", "grid_ok", "poses_ok", "Before", "Event",
           "before_ok", "event", "BoringBar", "SplitBore", "split_bore", "split_bores_ok", "FitsOk", "KeySeat", "fits_ok", "keyseat"]
# the catalogue's (open core O5: was aicad.parts')
CATALOGUE = ["BallBearing", "BallNut", "BallScrew", "BearingBlock", "Carriage", "Coupler", "DcMotor", "EndSupport",
             "FlangeNut", "Idler", "LeadScrew", "LinearBearing", "Nema", "PillowBlock", "Pulley", "Rail", "Rod",
             "Servo", "ServoHorn", "ShaftSupport", "dc_motor", "BLF42_01", "BLF42_02", "BLF42_03", "DC_MOTORS",
             "DcMotorSpec", *_data.__all__, "drive_data", "screw_data", *drive_data.__all__, *screw_data.__all__]
__all__ += [n for n in CATALOGUE if n not in __all__]

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/mech.kit`
KIT = register(Kit(
    name="mech", module=__name__, requires=("devices", "structure", "wiring"),
    summary="mechanisms: gears, belts, screws, springs, linkages, slides, fits and the statics of a pose; the motion "
            "parts they are bought as (motors, bearings, rails, pulleys, ball screws)",
    traits=mech_traits.TRAITS,
    # its catalogue (`aicad.kit.catalog_section`): its rows and the kinds they are of
    rows=("aicad.kits.mech.catalogue.data:ITEMS", "aicad.kits.mech.catalogue.drive_data:ITEMS",
          "aicad.kits.mech.catalogue.screw_data:ITEMS", "aicad.kits.mech.catalogue.dc_motor_data:ITEMS"),
    kinds=mech_kinds.KINDS,
    # its check that reads a facet (`aicad help analyses` lists it)
    readers=(Reader("mech.fits_ok", ("mean_temperature[part]",),
                    "each fit read at its two parts' mean temperatures as well as at 20°C, the bore grown past the shaft",
                    ("aicad.kits.mech.kernel.fits_measured",)),),
    materials=mech_materials.MATERIALS,  # its parts' pseudo-materials (effective densities), its bearing linings
    properties=mech_materials.PROPERTIES,  # a lining's bearing_pressure
    # its relation finder (W1, #40): a round in a BearingShell's bore turns in it, judged by its PlainBearing
    relation_finders=("aicad.kits.mech.kernel.shell_relations:find",),
    frame_springs=("aicad.kits.mech.kernel.spring_measured:Springs",),
    bored_holes=("aicad.kits.mech.kernel.split_bores:split_holes",),
    drawing_marks=("aicad.kits.mech.kernel.keyseat_marks:keyseats",),
    material_values=mech_materials.VALUES,  # an aluminium head's bare camshaft bores
    # its checks' warnings (`aicad.kit.process_section`): Gates' rules for quiet belt running (G2b), a clamp's span off its
    # slide or its tension change under Gates' minimum (G2b round 2); an inertia ratio near or over Oriental's limit,
    # a servo holding a preload, a rod's sag over its judged limit; a screw drive's axis that falls when unpowered, a
    # stalled motor's thrust past its support's or coupler's rating (R1)
    warnings=("belt-mesh", "belt-idler", "belt-face", "belt-tensioner", "belt-align", "inertia-ratio", "servo-preload",
              "rod-sag", "backdrives", "stall-thrust"),
    # the belt rules' warnings flag their belt (`BeltRule.warn_flags`): allow("belt-idler", on=self.belt) (#58.3)
    scopable=("belt-mesh", "belt-idler", "belt-face", "belt-tensioner", "belt-align"),
    # the codes that stop a build: a GearSpec, Mesh or Planetary refused at its line, with the fix (G1); a planar
    # linkage or its statics refused (the folding chair: its degrees of freedom, pins that do not meet, a range past
    # a toggle or out of reach); a belt that cannot be solved (G2b: fewer than two wraps, crossing spans, a wrap or
    # clamp off its plane, a toothed wrap on its back, ends that are not clamp frames, a closed loop with clamps); a
    # CompressionSpring refused at its line; the gear checks' failures (meshes_ok, turns_ok), as follows-rule is a
    # card rule's; tip_ok(measured=)'s fit needing the joints scaled outside 0.3 to 3x (R3: the model misses a term)
    # a plain bearing, shell, thrust washer or end float refused at its line; a lift curve, lobe, camshaft or cam drive;
    # a tie between motions refused at its line (W2: twice, a cycle, too late, a unit change with no ratio)
    stops=("bad-gear", "bad-linkage", "bad-tie", "linkage-pose", "bad-belt", "bad-spring", "bad-plain-bearing", "bad-cam", "gear-mesh-gap", "gear-interference",
           "calibration-out-of-range")))
