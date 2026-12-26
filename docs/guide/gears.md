# Gears

The gear kit: a planetary gearbox from `mech.Planetary.options`, helical gears, worms, racks and trains, proved to mesh and turn; the full reference is `uv run aicad help gears`. [Back to the guide](README.md)

An agent never draws a tooth by hand. It starts at the top, `mech.Planetary.options(ratio=, planets=, fits_in=, process=)` (`from aicad.kits import mech`), which picks tooth counts that mesh, fit and assemble, ranked and explained. The kit returns the gears' specs and their poses for any turn of the carrier (`crank`); the agent designs the carrier, the hubs and the bores itself, as ordinary parts. `mech.SpurGear` and `mech.RingGear` are ready-made gears, and `mech.gear_sketch` and `mech.ring_sketch` the outlines for a gear of your own. This is [examples/gearbox/](../../examples/gearbox/):

```toml project.toml
[project]
process = "fdm"
material = "petg"
```

```python
"""A planetary gearbox printed in PETG: the sun turns on a 5mm D-shaft, the ring is held, and the carrier turns
4.4 times slower. mech.Planetary.options picks the tooth counts (aicad help gears), and every gear sits at its pose
for the crank, so `aicad build parts/gearbox.py -o crank=3deg` turns the whole train.

Intake (all assumed: this is an example): about 4.5:1 from a 5mm D-shaft, inside 60mm across, light hand-turned
loads (no strength rating: torque is not modelled), PETG on a 0.4mm nozzle.
Options: Planetary.options ranks sun 15, planets 18, ring 51 (4.4:1) first; 14/16/46 (4.29:1) and 14/19/52 (4.71:1)
are further from 4.5. Module 1mm is the floor (designing-for-fdm): a 1.25mm set needs a rim over 60mm.
The standard: involute spur gears, 20deg pressure angle, module 1mm, KHK's dimensions, the ring's addendum cut to
0.91 against internal interference; every size comes from GB, none by hand. The D-shaft (bought in, modelled so the
sun's bore is checked against it): 5mm, 4.5mm across its flat (typical; check the motor's drawing).
Printing: each gear flat on its face (its axis along Z, the teeth along the layers); the carrier's plate on the bed,
its pins up. No bed chamfer on the gears: at module 1mm a 0.4mm chamfer would take most of a tooth's top land (0.48mm
at the smallest) at the first layer; tune the first layer, or raise [fits] gear_backlash if the bottom layer binds.
building-mechanisms: bought-in (the 5mm D-shaft, modelled here: the catalogue has no D-shaft; its flat typical);
stroke (mech.turns_ok over the carrier's turn, every gear at its pose); n/a: guide-rods, lead-screw, motor-mount,
reach, nut-traps, load-path and cables (no rods, linear bearings, lead screw, motor plate, screws, nuts, hung load or
cable here)."""
from aicad import Angle, Assembly, Extrude, Part, Sketch, deg, fit, mm, no_interference
from aicad.kits import mech

GB = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, process="fdm")[0]  # sun 15, planets 18, ring 51, module 1mm
WIDTH = 6 * mm
PIN = 3 * mm
SHAFT_D, SHAFT_FLAT = 5 * mm, 4.5 * mm  # the D-shaft's diameter and the size across its flat


class Carrier(Part):
    """A plate under the gears, a pin up through each planet, and a hole for the sun's shaft."""

    def build(self):
        self.plate = Extrude(Sketch.circle(GB.centre_distance + 5 * mm), 3 * mm)
        self.shaft_hole = Extrude(Sketch.circle(4 * mm).on(self.plate.end), cut=True)
        pins = [(p.u, p.v) for p in GB.planet_poses(0 * deg)]
        self.pins = Extrude(Sketch.circle(PIN / 2).on(self.plate.end).at_each(pins), WIDTH + 0.5 * mm)


class Shaft(Part):
    """The 5mm D-shaft, bought in: not printed, modelled for the checks."""

    process = "none"

    def build(self):
        self.rod = Extrude(Sketch.d_shape(SHAFT_D, SHAFT_FLAT), 15 * mm)


class Gearbox(Assembly):
    crank: Angle = 0 * deg  # the carrier's turn: every pose follows it

    def build(self):
        bore_d = fit(SHAFT_D, "clearance")
        bore = Sketch.d_shape(bore_d, SHAFT_FLAT + (bore_d - SHAFT_D))  # across the flat grows by the clearance too
        self.sun = mech.SpurGear(GB.sun, WIDTH, bore=bore).at(GB.sun_pose(self.crank))
        self.planets = mech.SpurGear(GB.planet, WIDTH, bore=fit(PIN, "clearance")).at_each(GB.planet_poses(self.crank))
        self.ring = mech.RingGear(GB.ring, WIDTH, GB.rim_d).at(GB.ring_pose())
        self.carrier = Carrier().at(GB.carrier_pose(self.crank, n=-3.5 * mm))
        self.shaft = Shaft().at(GB.sun_pose(self.crank, n=-10 * mm))  # turned with the sun, its flat on the bore's

    def checks(self):
        yield from GB.checks(parts=(self.sun, self.planets, self.ring))
        yield mech.meshes_ok(self.sun, self.planets, GB.sun_planet)
        yield mech.meshes_ok(self.planets, self.ring, GB.planet_ring)
        yield mech.turns_ok(self, GB, sun=self.sun, planets=self.planets, ring=self.ring)
        yield no_interference(self.carrier, self.planets)
        yield no_interference(self.sun, self.shaft)
        yield no_interference(self.carrier, self.shaft)


__main_part__ = Gearbox
```

Three checks prove it works. `GB.checks(parts=...)` is analytic and takes milliseconds, each gear held to the rules of the process its part is made by (an FDM gear's top land at least the nozzle; `process=` where there is no part, never the project's process; `options()` takes `process=` the same way, a search having no part): undercut, top land, contact ratio and the planetary conditions. `mech.meshes_ok` measures each meshing pair's gap against the mesh's flank gap (`gear-mesh-gap`: a gear misplaced or misphased). `mech.turns_ok` moves the built gears rigidly through one mesh period and fails where two touch (`gear-interference`, naming the crank and the pair). Backlash is one project setting, `[fits] gear_backlash` (0.1mm per gear by default, each tooth's thinning); raise it if printed gears bind. `aicad help gears` has the rest. [iso](../images/g1/gearbox-iso.png), [top](../images/g1/gearbox-top.png)

Helical gears, worms, racks and trains (G2a) follow the same layers. `mech.GearSpec(20, 1.5*mm, helix_angle=20*deg, hand="right")` is a helical gear: `module` is the normal module, a pair has opposite hands (`mech.Mesh` refuses one hand, naming the fix), and `mech.SpurGear` twists its teeth along a true helix (`Extrude(..., twist=)`; with `herringbone=True`, one Extrude whose two halves twist opposite ways). `mech.WormPair(module=, starts=, wheel_teeth=, worm_d=)` is a worm drive: the worm's axial module, its ratio, lead angle, centre distance and a `self_locking` band that is never a guarantee; `mech.Worm` is a ZI worm swept along a true helix, `mech.WormWheel` a plain helical wheel (point contact). `mech.Mesh(PINION, mech.RackSpec.of(PINION))` is a rack pair (`travel_per_turn` is π·m·z) and `mech.Rack` the rack, running its length along +x from its origin, in `segments=` when it is longer than the bed. A `mech.Train` chains pairs through shared shafts: one input turn places every member (`train.poses(train.input_at(member, position))`), and parts fixed to a member move with it (`carried=`: a carriage jointed to the rack's `back` port).

A slide is proved in two checks, each sweeping from where the members are built, every solid moved rigidly: `mech.turns_ok(self, train)` turns it one period finely (the teeth mesh, at any position), and `mech.turns_ok(self, train, over=train.input_for(self.rack, 80*mm), steps=16, also=[...])` runs the whole stroke coarsely from its start, sampling both ends, so a rack too short fails `gear-mesh-gap` where the pinion runs off it, and a carried carriage that hits the rail fails `gear-interference` (an `also=` pair with neither part moving is refused, naming `carried=`):

```python
"""A worm drive, a rack and the carriage on it: a 30:1 worm turns a wheel, a pinion on the wheel's shaft drives the
rack, built at the start of its 80mm stroke."""
from aicad import Assembly, Datum, Extrude, Length, Part, Sketch, deg, joint, mm
from aicad.kits import mech

DRIVE = mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)  # 30:1, centre distance 29.5mm
PINION = mech.GearSpec(24, 1.5*mm)
RACK = mech.Mesh(PINION, mech.RackSpec.of(PINION))  # 113mm of rack per pinion turn


class Carriage(Part):
    """A block on the rack's back: 60mm along it, 12mm deep, its mount on its +y face."""

    def build(self):
        self.body = Extrude(Sketch.rect(60*mm, 12*mm).at(30*mm, -6*mm), 8*mm)
        self.top = Datum.frame(normal="+y")
        self.port("mount", self.top)


class Rail(Part):
    """A fixed guide beside the carriage's path."""

    def build(self):
        self.body = Extrude(Sketch.rect(200*mm, 12*mm), 8*mm)


class Drive(Assembly):
    x: Length = -100*mm  # the rack's origin at the stroke's start: the pinion 100mm along the 120mm rack

    def build(self):
        self.worm_axis = DRIVE.worm_frame()
        self.worm = mech.Worm(DRIVE, 30*mm)
        self.wheel = mech.WormWheel(DRIVE, 8*mm)
        self.pinion = mech.SpurGear(PINION, 8*mm)
        self.rack = mech.Rack(PINION, 120*mm, 10*mm)
        self.carriage = Carriage()
        joint(self.rack.back, self.carriage.mount, offset=(30*mm, 0*mm, 0*mm))
        train = self.train()
        poses = train.poses(train.input_at(self.rack, self.x))
        self.worm.on(self.worm_axis, turn=poses[self.worm].turn)
        self.wheel.at(poses[self.wheel])
        self.pinion.at(poses[self.pinion])
        self.rack.at(poses[self.rack])
        self.rail = Rail().at(0*mm, -32.5*mm, 15*mm)  # beside the carriage (z 6 to 14mm), 1mm clear of it
        self.allow("potential-overhang", on=self.worm, reason="the worm prints on its end: its flanks overhang")

    def train(self):
        return mech.Train([(DRIVE, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90*deg)],
                          same_shaft=[(self.wheel, self.pinion, 6*mm)], carried=[(self.carriage, self.rack)])

    def checks(self):
        train = self.train()
        yield from DRIVE.checks(parts=(self.worm, self.wheel))
        yield mech.meshes_ok(self.worm, self.wheel, DRIVE)
        yield mech.meshes_ok(self.pinion, self.rack, RACK)
        yield mech.turns_ok(self, train)
        yield mech.turns_ok(self, train, over=train.input_for(self.rack, 80*mm), steps=16,
                         also=[(self.carriage, self.rail)], name="stroke")


__main_part__ = Drive
```

[examples/slide/](../../examples/slide/) is this drive with D-bores, its carriage locked by an M10 thumb screw in a tapped hole, and its stroke from -40 to 40mm of `travel` proved; `aicad build parts/slide.py -o travel=20mm` moves every member.

A `mech.Swing` is a part turned about an axis over a range, a servo's horn: `mech.Swing(self.horn, about=self.servo.shaft, range=(0*deg, 30*deg))` (`aicad help mech.Swing`). Rotary motion is newer than slides, so fewer calls take one yet:

| Call | Takes a Swing? |
|---|---|
| `mech.turns_ok(self, swing)`, `mech.turns_ok(self, [swing, follower])` | Yes: its whole range, each `mech.Follower` solved at each sample (no `over=`, no `allow=`) |
| `reach(..., at=swing.to(20*deg))` | Yes: a position inside its range, alone, in a list with slides' positions, or in `any_of([...])` |
| `mech.Follower(part, along="+z", rides_on=swing)`, `mech.lifts_ok(servo, follower)` | Yes: a part the swing lifts, and the servo's torque for it |
| `cables_ok(self, by=[slide, swing])` | Yes: in `by=`, not `at=`, with the other motions that move the cables' ends, clips and chains, each kept by `build()`; it samples the swing's turn |
| `self.port("lift", swing)` | Yes: a sub-assembly exports it, as it does a Slide |
| `mech.covers_ok(tip, area, by=[...])` | Not yet: Slides only, so a tip's reach over a swing's arc is not checked |
| `mech.drives_ok(motor, swing, speed=30*rpm, accel=0.5*s, ratio=50)` | Yes: a `Nema`, `DcMotor` or `Servo` on its turn, the load the statics by virtual work (its weight, springs, `loads=[Load(...)]` at the tip) and its inertia (E5) |
| `mech.balance_ok(self, [swing, ...])` | Yes: its springs against its weight at every pose, the residual within 5% of the largest gravity moment (E5) |
| `mech.Belt(..., tensioner=)` | Not yet: the Slide that moves one of the belt's idlers |
| `mech.turns_ok` over two joints | Not yet: a second Swing, or a Swing with a Slide, is refused. Sweep each swing alone, the other placed by an Angle param (`-o shoulder=30deg`) and built `at=` it |

Each "not yet" refuses a Swing at the call, naming what it takes. `mech.planar_motion(p0, p1)` returns `(turn deg, du mm, dv mm)`, the rigid motion in the plane that takes one `Pose` to another: `turns` of a planetary moves the sun and planets by it. It moves nothing itself and solves no linkage: for a closed loop of links, use a `mech.Linkage`.

### Linkages

A `mech.Linkage` is links pinned into closed loops in one plane, one turn driving them all: a four-bar, a folding chair. Each link (a child part or sub-assembly) is built at drive 0 in its own frame, its points in its own x and y; `mech.LinkPin(name, a, pa, b, pb, d=8*mm, bolt=[...])` says link `a`'s point `pa` turns on link `b`'s `pb`. The linkage solves where every link stands at any drive angle, places them, and is a motion like a Slide or a Swing:

```python fragment
self.lk = mech.Linkage(self.front, [
    mech.LinkPin("a", self.front, A, self.rear, A, d=8 * mm, bolt=[self.bolt_a_l, self.bolt_a_r]),
    mech.LinkPin("b", self.front, B, self.seat, B, d=8 * mm),
    mech.LinkPin("c", self.rear, C, self.struts, C, d=8 * mm),
    mech.LinkPin("d", self.struts, D, self.seat, D, d=8 * mm),
], drive="a", range=(0 * deg, 86.6 * deg), at=self.fold, normal="-y",
    rides=[(self.seat.pad_l, self.rear)], name="fold")
self.lk.place()                    # every link .at() its pose for `fold`
self.port("folding", self.lk)      # aicad render --animate folding
```

| Call | What it does |
|---|---|
| `mech.turns_ok(self, lk)` | Sweeps every pair of parts on two links (and each moving part against the still ones) over the whole range, continuously: a pair side by side along the plane's normal is proved apart at once, the rest bisected between steps. A pin's bolt is not swept against the link it turns in, nor a `rides` pair (a stop and what it bears on) |
| `lk.pose(link, angle)`, `lk.point(link, p, angle)`, `lk.pin_point(name)` | A link's frame (u, v, turn), a point of it, a pin, at an angle: for placing bolts and for a `check()` |
| `lk.to(angle)` | A pose for `reach(..., at=)`; with another's, `at=[lower.to(30*deg), upper.to(-20*deg)]`, in any order: a linkage grounded on another's link (a lamp's upper arm on the lower's elbow block) turns on it and is carried by it |
| `cables_ok(self, by=[lower, upper])` | Samples each drive over its range, as a Swing's turn: every cable end, clip or chain the links move (or a linkage grounded on them carries) read at each pose, the length at its worst and shortest named by `-o` overrides |
| `mech.stands_ok(lk, loads=, feet=, stops=, friction=0.3, weight=True, sides=2, curve="c")` | Its statics at one pose (`at=`, default as built), with each link's own weight read from the build (`weight=False` to leave it out), every load split between the two side frames by its lever across them and each side solved on its own: held, each stop pushing, on its feet, the feet's grip (shared by how hard each presses; `friction=None` for feet blocked by a test rig), each link's in-plane `weld.tube`s as beams against the metal's yield over 1.1, its cross rails as beams between their ends, each tube in compression against buckling (EN 1993-1-1 6.3.1, curve c for cold-formed tube, k = 1 between pins), each pin in shear, in bearing on the tube walls (EN 1993-1-8) and in the tube's crushing (its Table 7.2) |
| `mech.Push(link, at, (Fu, Fv), z=, side=)` | A load at a link's point, along the plane's axes; `z` across the frame (the link's own z) or `side` (0 to 1 between the side planes), the middle by default |
| `mech.Sling(a, rail_a, b, rail_b, load=, sag=, at=, pad=, z=)` | A canvas hung between two rails: its pull H = M0 / sag (the cable theorem; W L / 8 sag spread evenly) bends side rails out of their plane between the cross rails and presses those end-on, or enters the statics between rails crossing the plane; `pad` a loading pad (a diameter, or (length, width)) at `at` and `z` |

A linkage must have one degree of freedom (3(links - 1) = 2 (pins + slides) + 1), its pins must meet at drive 0, and its range must run through 0 (it may run past a turn: (0, 720deg)) and stop short of a toggle; each is `bad-linkage` at its line, naming the fix. A `mech.LinkSlide(name, a, pa, b, pb, along=)` in `Linkage(slides=[...])` is a prismatic joint: a piston in its bore, `a`'s point running on `b`'s line and `a` keeping its turn on `b` (a slider-crank: 4 links, 3 pins and 1 slide; `lk.travel("bore", angle)` reads the piston's place on its line; `stands` refuses slides for now). [examples/chair/](../../examples/chair/) is a folding camp chair: four welded frames, its fold swept and its open pose loaded through its canvases, on and off the middle.

Steel gears carrying power are rated, not only meshed. [examples/reducer/](../../examples/reducer/) is a two-stage helical reducer (19/67 twice, 12.4:1) in a grey-iron housing, its gears cut on and keyed to three shafts on 62xx ball bearings:

```python fragment
R1 = mech.Rating(STAGE1, torque=4.97 * N * m, speed=1440 * rpm, width=20 * mm, material="42CrMo4")
R2 = mech.Rating(STAGE2, torque=R1.torque_b, speed=R1.speed_b, width=26 * mm, material="42CrMo4")

def checks(self):
    yield from R1.checks()   # pitting, each gear's root bending, the overlap ratio
    yield from mech.ShaftLoads(gears=[(R1, "b", 10 * mm, 0 * deg), (R2, "a", -19 * mm, 180 * deg)],
                          bearings=[(-47 * mm, ball_bearing("6204")), (35 * mm, ball_bearing("6204"))],
                          speed=R1.speed_b, turning="cw").checks(life=20000 * HOUR)
    yield from mech.key_checks(25 * mm, R1.torque_b, 8 * mm)  # the key's straight length
```

`mech.Rating` is ISO 6336 method B for an external pair (its forces, contact and root stresses, safeties against S_H 1.0 and S_F 1.4); `mech.ShaftLoads` solves one shaft's two bearing reactions from its gears' forces in the shaft's own axes and reads each bearing's L10 life and static safety; `mech.parallel_key` and `mech.key_checks` are DIN 6885-1's keys and their hub pressure, and `mech.Key` the key as a part, jointed by its `seat` to its keyseat's floor so the build order takes it off with its shaft. In the build order two gears in mesh slide out of mesh along their axis, a helical pair turning as it goes (a herringbone does not): `SpurGear` and `RingGear` say so with their "gear" trait, and a shaft with its pinion cut on it says it with `traits = frozenset({"gear"})` and `spec = P1`. The loads are typed numbers, not read from the model: the shaft's z positions and the `toward` angles are the layout's, so keep them beside it (`aicad help gears`).

What gears lose depends on their load, speed and oil, and a spur stage can work it out:

```python fragment
STAGE = mech.Mesh(mech.GearSpec(48, 3 * mm), mech.GearSpec(80, 3 * mm))
LOSS = mech.MeshLoss(STAGE, torque=200 * N * m, speed=2000 * rpm, width=40 * mm, oil="ISO VG 68", oil_temp=66)
RATED = mech.Rating(STAGE, torque=200 * N * m, speed=2000 * rpm, width=40 * mm, oil="ISO VG 68", oil_temp=66)
```

The oil's base matters most: teeth slide several times easier in an ester turbine oil than in a mineral oil, so say so, `mech.Oil("turbine oil", 26.4, 5.1, 0.98, base="ester")`; the named oils are mineral. `LOSS.power` is the teeth's sliding and rolling and the gears' windage, by NASA's method (TP-1622), and `LOSS.least` to `LOSS.most` is the range the tests it was compared with fell in, 0.32 to 1.29 times that in a mineral oil and wider in an ester. In an ester the teeth are taken as ground, and a gear rolling under about 20m/s loses more in cooler oil. `RATED` passes on the torque that is left; without an oil it takes a typical 0.98. `mech.BearingLoss` is a rolling bearing's loss, and `mech.PlanetaryLoss` a planetary stage's with its ring held. On NASA's helicopter stage with three planets the measured efficiency is within the range at 122 of 124 duties; the two outside are at a tenth of full torque, where the real gears lost less. `LOSS.power` reads low there, 0.64 times the measured loss on average at full torque, so size a cooler from `LOSS.most`. Oil churned by a gear that dips into it is not counted, and a helical pair is refused.

A real gearbox may break the simple rules on purpose. `mech.Planetary.of(SUN, PLANET, RING, steps=(31, 32, 31, 32))` takes three `GearSpec`s as they are and repairs nothing: the ring may have more or fewer teeth than sun + 2·planet, its shift making up the difference (a refusal names the shift that does), and it may be cut at a module and pressure angle of its own, as long as the base pitch, module x cos(angle), is the same. `steps` are the tooth steps of 360deg/(sun + ring) from each planet to the next, for a sun and ring whose teeth do not divide evenly among the planets.

A planetary stage is rated whole, its ring held and its sun driven:

```python fragment
STAGE = GB.rating(torque=30 * N * m, speed=1500 * rpm, width=20 * mm, material="18CrNiMo7-6")

def checks(self):
    yield from STAGE.checks()
```

`STAGE.sun_mesh` and `STAGE.ring_mesh` are the busiest planet's two `Rating`s. Up to three planets share the load evenly; with four the busiest is taken to carry 1.2 times its share, with five 1.3 and with more 1.4 (IACS UR M56), unless `load_sharing=` says what yours do. A planet's teeth are pushed both ways each turn, so they are held to 0.7 of the bending limit. A thin rim raises the root stress, the ring's by its `ring_wall` and the planets' by `planet_rim=`, the metal between their teeth and their bore; a rim too thin for the method fails its check. `STAGE.carrier_torque`, `STAGE.ring_torque` and `STAGE.planet_bearing_load` size the carrier, the ring's fixing and the planets' bearings. At the root of a Black Hawk helicopter's ring gear the method's stress, with the load shared evenly, is 455MPa; NASA's strain gauges read 410MPa. That ring's fillet is not published, so a usual one was assumed.

