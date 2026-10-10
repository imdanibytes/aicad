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
above the nut). Tightened, the screw closes the slit on the rod; the slit's far end, past the screw, is the hinge:

    self.slit = Extrude(Sketch.rect(32 * mm, 1 * mm).on(self.block.top, offset=xyz(x=-24 * mm, y=0 * mm)), 16 * mm, cut=True)
    self.clamp = Holes(hole.nut_trap(M3, slot="+v", inset=4 * mm), at=[xyz(x=-14 * mm, z=8 * mm)]).through(self.block.front)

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
carried=[self.bearings, self.nut], rides=[self.rods, self.screw])` and `yield mech.turns(self, slide)`: its whole
range by default. Driven by a lead screw, the slide is the screw's driven member: `train =
mech.Train([(mech.LeadScrewPair(self.screw, self.nut), self.screw, slide)])` and `yield mech.turns(self, train)`,
over the rest of the slide's range by default (an over= outside it is refused). With the nut as the driven member,
name what it carries and the stroke: `mech.Train([(lead, self.screw, self.nut)], carried=[(self.carriage,
self.nut)], rides=[self.rods])` and `yield mech.turns(self, train, over=60 * mm)`. Each sweeps continuously, the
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
