# Decisions: building a CNC machine

Each indented code block below is built clean by aicad's tests (tests/skills/recipes.py), line for line; the
inline forms in the prose are the API's (aicad help api).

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
(`aicad help tip`).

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
