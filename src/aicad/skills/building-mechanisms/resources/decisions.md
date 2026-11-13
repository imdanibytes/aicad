# Decisions: building mechanisms

Each indented code block below is built clean by aicad's tests (tests/skills/recipes.py), line for line; the
inline forms in the prose are the API's (aicad help api).

## Guide rods: one fixed, one floating
Two rods held rigidly at both ends bind as soon as they are not exactly parallel. Fix one at one end (a press
seat, or a clamp), and let its other end and the other rod slide (slide bores):

    self.fixed = Holes(hole.bore(8 * mm, fit="press"), 12 * mm, at=[xyz(x=-26 * mm, y=0 * mm)]).through(self.block.top)
    self.floating = Holes(hole.bore(8 * mm, fit="slide"), 12 * mm, at=[xyz(x=26 * mm, y=0 * mm)]).through(self.block.top)

To clamp the fixed rod, slit the block from its end through the rod's bore, past the clamp screw, and put an M3
across the slit into a captive nut whose slot drops in from the top (the slot runs out through all the material
above the nut). Tightened, the screw closes the slit on the rod; the slit's far end, past the screw, is the hinge.
The slit opens the bore through the block's end, as a clamp's must, so allow the `hole-edge` lint on it. A hole
stops at the first gap open to the side, and the slit is one, so the clamp screw's hole takes `until="all"` to cross
it into the far half:

    self.slit = Extrude(Sketch.rect(32 * mm, 1 * mm).on(self.block.top, offset=xyz(x=-24 * mm, y=0 * mm)), 16 * mm, cut=True)
    self.allow("hole-edge", on=self.fixed, reason="the clamp's slit opens the fixed rod's bore by design")
    self.clamp = Holes(hole.nut_trap(M3, slot="+v", inset=4 * mm), at=[xyz(x=-14 * mm, z=8 * mm)], until="all").through(self.block.front)

## LM8UU retention
A press pocket alone lets the bushing walk out. Two pockets from either end, a lip left between
(`hole.bore(LM8UU, fit="press", shoulder=True)`, the lip 11.5mm across, midway between rod and outside, typical,
+ [fits] hole on FDM), each 28mm deep (the 24mm seat and the 4mm lip) so the second finds its material: the bushing
presses against the lip, the under-seat check holds the lip's thickness. The lower pocket's lip is a 1.7mm ring
overhanging the bushing's end: allow it on that feature alone.

    self.upper = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 28 * mm).through(self.body.top)
    self.lower = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 28 * mm).through(self.body.bottom)
    self.allow("potential-overhang", on=self.lower, reason="the lip under the lower pocket: a 1.7mm ring")

A retaining ring in the groove (groove_pitch 17.5mm on an LM8UU, MYT) is the other way: the part's
groove_a/groove_b ports are its places. One LM8UU in a short carriage: one pocket from the top, its lip on the bed
(no overhang).

## Lead screws
A lead screw fixed at one end only: the motor's coupler holds it; its free end runs in a loose guide (a slide
bore) or nothing. Fixed at both ends with a rigid nut, it fights the rods ("Both ends is a bad idea": the Duet3D
forum, https://forum.duet3d.com/post/62734?page=3). Float the nut (oversize its screw holes) or use a flexible
(helical) or Oldham coupler. Turn the coupler on the shaft so its set screws face the open side, and check them:

    self.coupler = Coupler(5 * mm, 8 * mm)
    joint(self.motor.shaft_tip, self.coupler.seat_a, turn=-90 * deg)
    self.screw = LeadScrew("Tr8x2", 100 * mm)
    joint(self.coupler.seat_b, self.screw.top)
    yield reach([self.coupler.set_a, self.coupler.set_b])

Motor above, its plate's screws come up from below: reach them with the carriage lowered (reach(...,
at=slide.to(0 * mm))); with the carriage raised it blocks them (examples/stage: the hand zone meets the carriage at
70mm). Motor below: its body hangs under its plate, which needs a cavity or a raised frame.

## Motor mounts
The plate follows the nema_motor card: the pilot through, the screws counterbored from below
(`hole.clearance(M3, seat="counterbore")`), M3x8 into the motor's 4.5mm threads through an 8mm plate. The plate's
top is a port the motor's face joints to (`joint(self.mount.seat, self.motor.face)`):

    yield screw_fits(M3, 8 * mm, through=self.mount.screws, into=self.motor.screw_holes)
    yield reach(self.mount.screws)

PETG or ABS: a stepper runs at 55 to 75°C (typical; forum reports, https://forum.v1e.com/t/fans-on-stepper-motors/36132?page=2),
past PLA's softening.

## The stroke
A carriage on rods: `slide = mech.Slide(self.carriage, along="+z", range=(0 * mm, 60 * mm), at=self.travel,
carried=[self.bearings, self.nut], rides=[self.rods, self.screw])` and `yield mech.turns_ok(self, slide)`: its whole
range by default. Driven by a lead screw, the slide is the screw's driven member: `train =
mech.Train([(mech.LeadScrewPair(self.screw, self.nut), self.screw, slide)])` and `yield mech.turns_ok(self, train)`,
over the rest of the slide's range by default (an over= outside it is refused). With the nut as the driven member,
name what it carries and the stroke: `mech.Train([(lead, self.screw, self.nut)], carried=[(self.carriage,
self.nut)], rides=[self.rods])` and `yield mech.turns_ok(self, train, over=60 * mm)`. Each sweeps continuously, the
moving parts against every other part and the train's own gears and pulleys. Translating parts are bisected between
the samples, so a collision between two samples is found; a turning gear or pulley is checked at the samples, and a
contact found there is bisected back to where it starts. A failure names the first contact's position, to 0.1mm.
The rides (the rods, the screw) are left out: they run through the carriage. Only the slide's part and `carried=`
move: list everything that rides on the carriage (bearings, the nut, a clamped tool) in carried=, or a pose and the
stroke leave it behind (a failure then says it "does not move").

## Designing for tool reach
reach() sweeps the screw's key (DIN 911: its long arm) and a Ø20mm hand (typical) from each head: conservative.
The tool follows the screw: a socket head (or an ISO 10642 flat head) a hex key, a Phillips head a screwdriver
(tool=screwdriver()), a thumb screw a finger zone (tool=thumb_screw(knob_d)). A port whose hardware is a screw is
checked too: a coupler's set screws, grub screws that take ISO 4026's smaller key (an M3's 1.5mm). `room` is where
the hand grips the key: the free length from the head to the hand zone (default the long arm in the socket). A
blocked screw names the part in the way and each fix that clears it: a grip (the key's short arm, room=18*mm, or
another room), a ball-end key (tool=ball_key(), at a room), or an access hole of a given diameter through the part
in the way. Put screws where a hand reaches them: turn a coupler on its shaft
so its set screws face the open side (the lead screws recipe); a screw only reachable with the carriage moved
says so (at=slide.to(...)). A screw driven at the bench before the next part goes on (a flange nut's, before the
lead screw is threaded through it) is not checked in place: the docstring says so.

## Nut traps
`hole.nut_trap(M3)` is a hex pocket (ISO 4032's 5.5mm + [fits] nut 0.3mm), the screw's clearance on through it;
`screw_fits(M3, L, through=..., into=<the trap>)` checks the screw reaches a pitch past the nut and stops short of
the floor. Top-loaded from the face away from the bed, it needs nothing; designing-for-fdm has the print rules.

## The load path
A flange nut's flange goes under the carriage, its body up through it: the carriage's weight bears on the flange.
Hung from the flange's screws, it pulls them out of the print (the load-path note).

`holds_ok(*path, loads=..., supports=...)` checks a load path as a frame (aicad help structure): yield it on each belt
loop (the motor's tower, what joins it to the idler's mount, the mount) and on the heaviest load (a bed on its
blocks). The loads come from the model: each belt's tension, the weight, each drives check's peak; add a `Load` only
for what the model cannot know (a pen pressing, a hand). belt_ok's frame rule then says what tension the tensioner
can reach. A belt pulls its two wraps together with twice its span tension (89N for a 6mm GT2 at Gates' general):
round a base below the belt that moment folds a printed frame (the G2b probe's split base: 12.1N·m at its seams, its
wraps closing 103mm with the joints rigid, 164mm pinned, in linear theory far outside its validity); along a path at
the belt's height it barely moves (0.08 to 0.15mm with the rods bearing on both towers).

## A belt axis
An open belt clamped at the carriage is the default for a carriage that runs back and forth (Prusa, Ender, Voron,
EleksDraw: Gates' "reciprocating carriage drives"): a pulley on the motor, an idler at the far end, the belt's two
ends in the carriage's clamps. Declare it, don't draw it: name the wraps in order along the belt, each with its sense
as the belt goes round it seen from +z (the belt plane's side), and the clamps it ends in; aicad solves the path at
the pitch line, its length, wrap and teeth in mesh, and builds the band. One `Slide` for the carriage goes to
`belt_ok` (its spans: the belt's length change over the stroke, as tension, under the stroke limit) and to `turns`
(the band re-solved at every step); which way a + turn moves the carriage is measured at build, and a Train's
stroke (`turns(self, train, over=...)`) says it in its message. The length to cut is `belt_ok`'s (the path and both clamps' teeth, to an even mm). A closed loop
(`closed=True`, snapped to a stock length) is for shaft-to-shaft drives only. `aicad help belts` has the rules.

    R = Pulley(20).spec.pd / 2  # the 20T's pitch radius: the top run's y
    OFF = clamp_pitch_offset(hole.belt_clamp()) * mm  # a clamp's pitch line, off its slot's centre line


    class BeltCarriage(Part):
        """A carriage over the top run, a toothed clamp at each end (ridges on -v, toward the pulleys' centres)."""

        process = "fdm"

        def build(self):
            self.block = Box(80 * mm, 14 * mm, 11 * mm).at(0 * mm, R, 2.5 * mm)
            self.clamp_a = Holes(hole.belt_clamp(), at=[xyz(x=-30 * mm, y=R - OFF)]).through(self.block.top)
            self.clamp_b = Holes(hole.belt_clamp(), at=[xyz(x=30 * mm, y=R - OFF)]).through(self.block.top)
            self.port("a", self.clamp_a)
            self.port("b", self.clamp_b)


    class IdlerSlider(Part):
        """The idler's slider: the tensioner's slide moves it (a slot and a pull screw in a real design)."""

        process = "fdm"

        def build(self):
            self.body = Box(20 * mm, 24 * mm, 4 * mm).at(0 * mm, 0 * mm, -5 * mm)


    class BeltAxis(Assembly):
        """One belt axis: a stepper and a 20T pulley at x -150, a 20T idler on a tensioner at x 150, the belt clamped at
        the carriage; the belt's plane at z 10."""

        def build(self):
            self.motor = Nema(17, 40 * mm).at(-150 * mm, 0 * mm, -2 * mm)
            self.pulley = Pulley(20)
            joint(self.motor.shaft, self.pulley.bore)
            self.slider = IdlerSlider().at(150 * mm, 0 * mm, 0 * mm)
            self.idler = Idler(20).at(150 * mm, 0 * mm, 5.75 * mm)
            self.carriage = BeltCarriage()
            self.tension = mech.Slide(self.slider, along="+x", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.idler])
            self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.carriage.a, self.carriage.b),
                                  tensioner=self.tension)

        def checks(self):
            travel = mech.Slide(self.carriage, along="+x", range=(-90 * mm, 90 * mm), at=0 * mm)
            yield from mech.belt_ok(self.belt, slide=travel)
            yield mech.turns_ok(self, travel)
            yield mech.drives_ok(self.motor, mech.Train([(self.belt, self.pulley, travel)]), accel=2000 * mm / s**2,
                              speed=200 * mm / s)

## A printed tooth clamp
`hole.belt_clamp()` is a slot dropped into a face, eight ridges on its -v wall that the belt's teeth sit between
(six teeth at least for the belt's full strength, Polytech; eight on a print), as deep as the belt is wide + 0.5mm.
The belt leaves the slot's end that faces its next wrap, on its pitch line: `clamp_pitch_offset` (0.314mm) from the
slot's centre line, away from the ridges. Put the ridges toward the pulleys' centres (where the belt's teeth face)
and the slot's centre that far inside the run: the belt's line may stray at most 0.2mm (assumed) across the grip
from its span's tangent (`belt_ok`'s clamps rule). Its holes' roles are `clamp` (the slot) and `teeth` (the ridges),
which the wall lints leave out. `hole.belt_clamp(teeth=False)` is a plain slot for a screwed plate.

    self.block = Box(80 * mm, 12 * mm, 10 * mm).at(0 * mm, R, 3.5 * mm)
    self.a_slot = Holes(hole.belt_clamp(), at=[xyz(x=-30 * mm, y=R - OFF)]).through(self.block.top)
    self.b_slot = Holes(hole.belt_clamp(), at=[xyz(x=30 * mm, y=R - OFF)]).through(self.block.top)
    self.port("clamp_a", self.a_slot)
    self.port("clamp_b", self.b_slot)

## An idler tensioner
The idler rides on a slider in a slot of its mount; an M3 pull screw through the mount's lug into a nut captive in the
slider (`hole.nut_trap(M3, slot="+v", inset=3 * mm)`, dropped in from the top) pulls it away from the motor and locks
it there. Lockable: a screw, never a free spring on an axis that reverses (Gates p. 68; `lockable=False` warns). Its
range must take up 2mm (a tooth) + the stretch T·L/EA + 2 x 2mm of installation slack (`belt_ok`'s tensioner rule; a
closed loop also takes Table 11's centre-distance tolerance), and the mount carries twice the general tension (89N
on a 6mm belt with 180deg of wrap, Gates p. 66). The lug is 6mm and the nut 2.4mm: an M3x25 reaches one pitch past
the nut (`screw_fits`), and the bore runs on past it, so the screw never bottoms as the slider comes to the lug.

    class TensionSlider(Part):
        """The idler's slider, 36 x 20 x 10mm under the idler (the belt's plane at z 10): an M3 nut captive in it, dropped
        in from the top (slot="+v": up, on its +x face), 3mm in from its +x end; the pull screw's bore runs on to 20mm."""

        process = "fdm"

        def build(self):
            self.body = Box(36 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, -4.25 * mm)
            self.nut = Holes(hole.nut_trap(M3, slot="+v", inset=3 * mm), 20 * mm,
                             at=[xyz(y=0 * mm, z=0.75 * mm)]).through(self.body.right)


    class TensionMount(Part):
        """The slider's mount: a floor, two rails the slider runs between (0.2mm a side) and a 6mm lug 7mm past the
        slider's end, the M3 pull screw through it."""

        process = "fdm"

        def build(self):
            self.floor = Box(58 * mm, 30 * mm, 3 * mm).at(3 * mm, 0 * mm, -7.25 * mm)
            rails = [Pose(0 * mm, y, -4.25 * mm) for y in (-12.5 * mm, 12.5 * mm)]
            self.rails = Box(52 * mm, 4.6 * mm, 10 * mm).at_each(rails)
            self.lug = Box(6 * mm, 30 * mm, 13 * mm).at(28 * mm, 0 * mm, -4.25 * mm)
            self.pull = Holes(hole.clearance(M3), at=[xyz(y=0 * mm, z=0.75 * mm)]).through(self.lug.right)

The slider is the tensioner's `Slide`, the idler carried; the belt takes it as `tensioner=`, and `belt_ok` re-solves
the belt at its range's two ends (a stroke that moves the idler changes the belt's length by design):

    self.mount = TensionMount().at(150 * mm, 0 * mm, 0 * mm)
    self.slider = TensionSlider().at(150 * mm, 0 * mm, 0 * mm)
    self.idler = Idler(20).at(150 * mm, 0 * mm, 5.75 * mm)
    self.tension = mech.Slide(self.slider, along="+x", range=(-6 * mm, 6 * mm), at=0 * mm, carried=[self.idler])
    self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.carriage.a, self.carriage.b),
                          tensioner=self.tension)

    yield screw_fits(M3, 25 * mm, through=self.mount.pull, into=self.slider.nut)
    yield reach(self.mount.pull)

## A servo pen lift
A servo lifts the pen and gravity lowers it (Evil Mad Scientist: a pen and holder at most 45g, no rubber bands): the
horn is a `mech.Swing` about the servo's shaft, the sleeve a `mech.Follower` riding on it (`carried=` the pen); the
follower rises against gravity and falls back to its stop. At the swing's low end the sleeve rests on its stop (the
pen on the paper), clear of the horn, so the servo holds nothing there (`lifts` warns servo-preload otherwise).
`turns` over the swing solves the sleeve at each step and reports its travel; `lifts` sets half the stall against the
pen's weight on the horn's arm. The horn's sizes are assumed (measure yours: `ServoHorn(spec=...)`); its hub seats on
the spline (`joint(self.servo.shaft, self.horn.hub)`), so the servo rides the swing (`rides=[self.servo]`). The tabs'
height spreads 15.9 to 17mm across makers: slot the tab holes of whatever holds the servo.

    class PenSleeve(Part):
        """The pen's sleeve: a Ø16 tube on x 41, y 8 (a Ø10 pen in its bore), a collar out over the horn's arm, 0.9mm
        above it when it lies level: the follower. Printed on its top (the collar's top flush with the tube's)."""

        process = "fdm"
        print_direction = (0, 0, -1)

        def build(self):
            self.tube = Cylinder(8 * mm, 30 * mm).at(41 * mm, 8 * mm, -23 * mm)
            self.collar = Box(8 * mm, 6 * mm, 4 * mm).at(32 * mm, 8 * mm, 3 * mm)
            self.bore = Holes(hole.bore(10 * mm, fit="slide")).through(self.tube.top)


    class PenLift(Assembly):
        """A servo pen lift: an SG90 lying along +x, its single horn on the spline (the arm along +y, level at 0deg), the
        sleeve's collar over the arm. The horn lifts the sleeve and the pen; gravity lowers them."""

        def build(self):
            self.servo = Servo("SG90").at(0 * mm, 0 * mm, 0 * mm, axis="+x")
            self.horn = ServoHorn("SG90", "single")
            joint(self.servo.shaft, self.horn.hub)
            self.sleeve = PenSleeve()
            self.pen = Pen()

        def checks(self):
            swing = mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), rides=[self.servo])
            pen = mech.Follower(self.sleeve, along="+z", rides_on=swing, carried=[self.pen])
            yield mech.turns_ok(self, [swing, pen])
            yield mech.lifts_ok(self.servo, pen)
            yield reach(self.servo.tab_holes)

## A rod along an axis
`.at(x, y, z, axis="+y")` lays a part's own +z along the axis: a rod, a motor or a servo lying down. The part's +x
goes to the first of +x, +y, +z not parallel to the axis (`aicad help frames` has the table); `turn=` turns it about
the axis.

    self.rod = Rod(8 * mm, length=100 * mm).at(0 * mm, 0 * mm, 20 * mm, axis="+y")
    self.motor = Nema(17).at(60 * mm, 0 * mm, 30 * mm, axis="+y")
    self.servo = Servo("SG90").at(-60 * mm, 0 * mm, 30 * mm, axis="+y", turn=90 * deg)

## A stiff belt loop
Carry the belt's pull at the belt's height: the X rods bearing on both towers' faces (their ends butting the motor's
bridge and the idler's mount, the rods then in compression), or ribs from the motor's plate to the idler's mount
beside the belt; never only round a base below it. Each tower is held down to what it stands on (screws into
inserts), and a printed part beside the motor is ABS or ASA (50C there halves PETG's allowable). Check it with
holds_ok(...) on the loop and belt_ok's frame rule:

    class LoopFrame(Part):
        """The motor's plate, a deck to the idler's mount and two ribs beside the belt, one ASA piece."""

        process = "fdm"
        material = "asa"

        def build(self):
            self.plate = Box(50 * mm, 50 * mm, 5 * mm).at(-75 * mm, 0 * mm, -4.25 * mm)
            self.deck = Box(101 * mm, 50 * mm, 7 * mm).at(-0.5 * mm, 0 * mm, -4.25 * mm)
            self.ribs = Box(200 * mm, 6 * mm, 18 * mm).at_each([Pose(2 * mm, y, -4.25 * mm) for y in (-22 * mm, 22 * mm)])
            self.floor = Box(58 * mm, 50 * mm, 3 * mm).at(78 * mm, 0 * mm, -4.25 * mm)


    class StiffLoop(Assembly):
        def checks(self):
            travel = mech.Slide(self.carriage, along="+x", range=(-20 * mm, 20 * mm), at=0 * mm)
            yield from mech.belt_ok(self.belt, slide=travel)
            yield holds_ok(self.frame, loads=self.belt)

With the probe's towers on a split base, holds names the folding tiles and the seams' couple; with the rods bearing on
both towers (and the motor's bridge on foot blocks, not 6mm tabs bending across their layers) it passes.

## Two axes from one sub-assembly
A machine of repeated axes (a plotter's X and Y) builds the axis once, as an Assembly in its own frame, and places
it twice; the second turned (`.at(..., turn=90 * deg)`). The axis exports what the machine checks: its travel (a
motion port), its belt and carriage (part ports):

    class LoopAxis(StiffLoop):
        def build(self):
            super().build()
            self.slide = mech.Slide(self.carriage, along="+x", range=(-20 * mm, 8 * mm), at=0 * mm)
            self.port("travel", self.slide)
            self.port("carriage", self.carriage)
            self.port("belt", self.belt)


    class TwoAxes(Assembly):
        def build(self):
            self.x = LoopAxis().at(0 * mm, 0 * mm, 60 * mm)
            self.y = LoopAxis().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield mech.turns_ok(self, [self.x.travel, self.y.travel])
            yield from mech.belt_ok(self.y.belt, slide=self.y.travel)

The axis' own checks (its drive, its rods' sag, its screws) stay in its checks(); the machine's are the ones that
meet both axes: the rectangle, reach (a screw of one axis under the other's carriage), holds through the base. A
check that names a part the axis does not export is refused, naming the port to add. Exports go one level at a time: a
Swing and its Follower each have their own, and a level up forwards its child's (`self.port("pen", self.head.pen)`,
never `self.gantry.head.pen`). drives, sag, lifts and belt_ok are measured inside the lowest sub-assembly holding the
part and the motion, so a turned axis reads as it does alone. examples/plotter is the whole machine.

## A router's ball-screw axis
A router's axis is bought parts on a machined bed: an SFU1204 between a BK10 (fixed, at the motor) and a BF10, its
nut under the table, the table on four MGN12H, a NEMA 23 through a slit coupler (the 25mm class, 2N·m: a hobby
helical coupler's 1N·m is under a 23HS22-2804S's 1.2N·m holding torque). Joint the screw to its supports by their
shoulders, the coupler to the screw's motor journal and the motor's shaft tip to the coupler (never .at(): a
placement off its seat leaves the shaft short of it); the nut sits on the screw's axis, 22mm up (the BK10's centre
height), under the table:

        self.bk = EndSupport("BK10").at(200 * mm, 0 * mm, 0 * mm, turn=-90 * deg)
        self.screw = BallScrew("SFU1204", 450 * mm)
        joint(self.bk.shoulder, self.screw.shoulder)
        self.bf = EndSupport("BF10")
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.nut = BallNut("SFU1204").at(0 * mm, 0 * mm, 22 * mm, axis="+x")
        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b)
        self.motor = Nema(23, model="23HS22-2804S")
        joint(self.coupler.seat_a, self.motor.shaft_tip)

The slide moves the table and carries the nut and the carriages; it rides the rails and the screw (the parts that
stay put under what it moves):

        slide = mech.Slide(self.table, along="+x", range=(-100 * mm, 100 * mm), at=0 * mm,
                           carried=[self.nut, self.carriages], rides=[self.rails, self.screw])

and drive it as a ball screw, its supports and coupler named, at its driver's supply, with the cut stated:

        pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
        yield mech.drives_ok(self.motor, slide, via=pair, accel=1000 * mm / s ** 2, speed=100 * mm / s, supply=48,
                          force=30 * N)

drives gives four results: the torque (its accuracy reported), the speed (critical speed, the DN limit), the thrust
(buckling; a stalled motor into the BK10 and through the coupler) and the holding. A vertical axis falls when
unpowered unless a brake holds it, a counterbalance (`counter=`) or its guides' friction does. On this axis,
`Nema(23, model="23HS22-2804S", brake=1.5*N*m)` holds it with no warning. A braked `Nema(23, model="PKP268D28M-L")`
holds it too, but its 2.26N·m stalled on a 1204 pushes 3.2kN into a BK10 rated 3.1kN and is over the coupler's
2N·m: drives warns stall-thrust, and the fix is a driver current limit or the 1.2N·m motor with a brake. The machine sweeps its three axes with the cutter allowed into the spoilboard and
checks the area: `aicad help cutting`. examples/router is a whole router built from this axis.

## A router's tool tip

How far the tip gives under the cut: state the tolerance the work needs and the force the axes are driven against,
and check the cutter's tip against the spoilboard over the three axes (x, y, z its three `mech.Slide`s):

        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z])

To read the cutter at its cut's peak while the loop stays at the design force (a frame whose modes sit under tooth
passing responds to the mean), pass the cut beside the force; its runout decides the effective teeth:

        cut = cutting_force("hardwood", self.x.cutter, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm, spindle=self.x.spindle)
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, cut=cut, within=0.1 * mm, by=[x, y, z])

It reads each direction as a band and passes, fails, or straddles naming the smallest set of terms whose stiff
ends settle it (`decides:`), each with its fix and a test. A fail names its top term; a straddle follows
`decides:`, which may pair the top term with another or leave it out. Read the top term before buying stiffer
rails: on the router the cutter's stickout was first, so it took a shorter catalogue cutter (the Onsrud 63-620,
32.8mm out: x0.35 to x0.375 the #201's term at the same force) at 0.04mm a tooth (on the DC52's listed 0.05mm of
runout the #201 at that feed cuts on one tooth, its peak three times the Onsrud's). Along Y and Z it now passes
(R3 reads its flat plates as superelements held where they are screwed); X is settled by the cutter at its stiff
end, which a dial settles, and the guides never decide. A one-beam gantry on single brackets fails on the brackets, each a friction
pivot in the beam's torsion, which a second bracket, a joining plate or a brace fix and stiffer rails do not
(`aicad help stiffness`).

Its plates are read as plates: a flat plate on the loop is a Ritz superelement, banded only by how its screw groups
grip (three or more screws off one line rigid at their centres, to their mean), so a part meant to be a stiff plate
is drawn flat with parallel faces, its ribs and bosses parts of their own; an angle (the router's foot brackets) keeps
R2's far wider band and says "not a superelement" and why. Once the machine is built, a dial at the tip says where
in its band it sits: `measured=[mech.Dial(along="x", moved=0.06*mm, force=50*N, resolution=0.01*mm)]` on the same
check scales the joints by one factor to the reading. A refusal, `calibration-out-of-range`, means the model misses
a term (its message lists the omitted terms and what a dial reads that the model doesn't): add the term or check
the test, never move the reading. A measured bracket coupon goes on the bracket, `Bracket("HBLFSN5",
stiffness=700*N*m)`. examples/htmcnc is the check against a measured machine: X brackets its reading, Z centres
within 2x, Y and the load-point split miss, each recorded rather than loosened.
