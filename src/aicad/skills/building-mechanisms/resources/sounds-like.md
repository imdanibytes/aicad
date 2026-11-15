# Sounds like

What a user says about a mechanism, and what it points to.

| the user says | in aicad |
|---|---|
| "a focus stage", "a Z axis" | a lead-screw Train, turns over the stroke |
| "a fan", "a blower", "an impeller in its volute", "spin it a full turn" | mech.Spin and turns_ok: the revolved envelope proves every angle at once |
| "LM8UU", "linear bearings" | LinearBearing, hole.bore(LM8UU, fit="press", shoulder=True) |
| "a stepper", "NEMA 17" | Nema(17), the nema_motor card for its plate |
| "every screw reachable", "can I get a key in there?" | reach() on every screw, at the carriage's position |
| "nut traps", "a captive nut" | hole.nut_trap |
| "the carriage binds", "the rods jam" | one rod fixed (a press seat), the other floating (a slide bore) |
| "the screw wobbles", "Z banding" | the lead screw fixed at the coupler only, the nut floating or a flexible coupler |
| "a belt drive", "a timing belt", "GT2" | mech.Belt, belt_ok, hole.belt_clamp |
| "a pen lift", "a servo" | Servo, ServoHorn, mech.Swing + mech.Follower, mech.lifts_ok |
| "will the motor cope?" | mech.drives_ok (torque at speed and the inertia ratio) |
| "wiring", "a cable chain", "how long do I cut the cables?" | Cable through a DragChain (junctions before it), cables_ok, aicad export --format cables (aicad help cables) |
| "a lamp's cable over its arms", "a cable through a linkage" | Cable, cables_ok(self, by=[lower, upper]): each mech.Linkage's drive sampled, a linkage grounded on another's link listed with it (aicad help gears) |
| "a spring between the arms", "an extension spring", "a balance spring stretches as it moves" | mech.ExtensionSpec and mech.ExtensionSpring(spec, a, b) between two ports: turns_ok re-solves it at every pose; mech.springs_ok(self, motions) its force and stresses (EN 13906-2) at every pose (aicad help gears) |
| "which wire goes where", "a pinout", "a terminal table", "a wiring diagram" | pins= on the ports, cores landed by role (Cable(wiring=) where it is yours), yield from wiring_ok(self), wiring.md and aicad drawing --wiring (aicad help wiring) |
| "cable clips", "tie mounts", "push pins", "stick-on clips" | Clip("HT_MB4A", on=..., face=..., at=..., along=...) from aicad catalog clip, its mount cut by the host's process (aicad help clips) |
| "the chain is turned round", "it fails only at the far end of the stroke" | DragChain(..., reverse=True): a chain laid end for end (turn=180*deg) takes the slide's position as is |
| "the motor's wire comes out the wrong side" | Nema(..., lead_at="+x"): its lead leaves that side, as turning the motor on its square of screws does |
| "I measured it with a dial", "my machine deflects 0.1mm at 50N" | tip_ok(..., measured=[mech.Dial(along=, moved=, force=, resolution=, at=)]); calibration-out-of-range: the model misses a term (aicad help stiffness) |
| "how far does the arm's end move under 20N?", "the body's deflection under the clamp", "is this bracket stiff enough?" | structure.stiffness_ok(self.arm.end, self.base, load=20*N, within=0.05*mm): any point against a ground part, the same loop, bands and fixes as tip_ok, in a structure's words (aicad help stiffness) |
| "how stiff is this bracket?", "I tested a corner" | the bracket coupon, then Bracket("HBLFSN5", stiffness=...*N*m) (aicad help stiffness) |
| "it says not a superelement" | the plate gate refused it (an angle, a rib, a printed part): its term says why; a flat plate with parallel faces is solved |
| "will it resonate?", "what's its natural frequency?" | tip_ok's first mode line: the lumped model's, between Dunkerley and Rayleigh on the same model; low-first-mode under 30Hz |
| "it should stay where I leave it", "a spring-balanced lamp", "is it balanced?" | mech.balance_ok(self, [lower, upper]): the residual of weight against springs by virtual work at every pose, the worst pose and the spring change (initial tension, coils) that balances it |
| "what motor for the fan?", "a BLDC", "a brushless motor", "size the motor on this arm" | mech.drives_ok(DcMotor("42BLF01"), spin, speed=4000*rpm, accel=1*s, drag=mech.FanLaw(...)) on any coordinate (aicad catalog bldc); a Nema or a Servo on a swing or linkage the same way (ratio=, lead= on a slide) |
