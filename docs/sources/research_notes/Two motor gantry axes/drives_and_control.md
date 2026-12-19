# Two drives in step: the electronics and control

Scope: how a gantry driven by two screws or belts (one per side) is wired, controlled, homed square, sized and protected against one side slipping; and the one-motor cross-shaft alternative. Researched 2026-10-13. Builds on, and does not repeat, `reports/Router drive parts and tool tip.md` and `reports/Router stiffness and machining rules.md`. Numbers marked "(derived)" are my arithmetic from cited formulas and stated assumptions; the script is reproduced in the Inferences of the relevant question so the writer can check it.

Source quality key: **[primary]** manufacturer manual/catalogue, controller source code or official docs, paper, patent; **[forum]** user or staff forum posts; **[blog]** vendor/retail blog; **[snippet]** seen only in a search-engine excerpt, page not fetched.

---

## Q1. Two steppers on one driver: series vs parallel wiring, current and torque, and maker/manufacturer guidance

### Takeaway
Two motors on one driver is the cheapest option and works, but it cannot auto-square. Series wiring keeps full current, and so full low-speed torque, in each motor, but it doubles the load inductance, so top speed falls. Parallel wiring splits the driver's current between the motors unless the driver is set to twice the current. Drives that sense the motor to damp resonance (Gecko, and Leadshine's auto-tuning digital drives) assume one motor per output, and forum guidance is to use one driver per motor.

### Cited Findings
- Gecko's "Step Motor Basics" (Mariss Freimanis, Geckodrive): "The motor's output power is proportional to the power supply voltage divided by the square root of the motor inductance." A half-winding (parallel) connection "delivers twice as much power as a full winding connection at a given power supply voltage" because "full-winding inductance is four times higher than the half-winding inductance", and "a parallel-connected motor delivers performance identical to a series-connected motor running at twice the power supply voltage." — [Gecko Step Motor Basics, primary](https://www.forum.linuxcnc.org/media/kunena/attachments/28339/Step_motor_basics.pdf)
- Same Gecko document: below the corner speed the drive is a current source (torque flat); above it "the motor's inductive reactance limits current and the drive becomes a voltage source". For series-connected 8-wire motors, "set the drive current to exactly half of the motor's rated parallel current rating". Supply voltage should be 3–25× the motor's rated voltage. Note these statements are about the two windings *inside one motor*, not two motors. — [Gecko Step Motor Basics, primary](https://www.forum.linuxcnc.org/media/kunena/attachments/28339/Step_motor_basics.pdf)
- Gecko also describes mid-band resonance: "A step motor is highly resonant because it is a mass-spring system". Uncompensated, you can accelerate through the resonant band but cannot run in it continuously. — [Gecko Step Motor Basics, primary](https://www.forum.linuxcnc.org/media/kunena/attachments/28339/Step_motor_basics.pdf)
- "Driving 2 steppers from one Gecko drive is not a good idea. Gecko drives monitor feedback from the motors to actively stabilize them. With 2 motors connected the results are unpredictable. It would work better to use a single step & direction source to drive 2 Gecko drives with one motor attached to each." This comes from Tim Goldstein (a Sherline/Mach1 dealer, not Gecko staff) on the CAD_CAM_EDM_DRO list in 2002. A reply in the same thread predicts the two coils would "interact" and calls the outcome unpredictable unless the motors were hard-coupled. — [Yahoo CAD_CAM_EDM_DRO archive, forum](https://buildbotics.com/archive/cad_cam_edm_dro/messages/53089.html)
- Leadshine DM542E manual: "When powered on a DM542E will automatically configure itself with the best settings to match the driven stepper motor". It lists "Anti-Resonance" and "Auto-tuning to match wide-range NEMA 11, 17, 23 and 24 stepper motors". It warns that "parallel and serial connections of motor coils will significantly change resulting inductance and resistance, it is therefore important to set drive output current depending on motor phase current, motor leads and connection methods." I found no Leadshine statement about connecting two motors to one DM542E. — [Leadshine DM542E user manual, primary](https://www.leadshine.com/upfiles/downloads/d5375bf4c28b5c75b2d150c9762781c9_1651052967281.pdf)
- V1 Engineering's archived wiring page (MPCNC Burly / LowRider 2 era) says that **series** gives the "Same amp draw as a single stepper (heat), twice the power, slightly less top speed." **Parallel ("don't do it this way")** gives "Twice the amp draw as series (heat) less power, slightly higher top speed", with "the far motor getting one coil wired in reverse". V1 now ships "dual endstop" firmware with one driver per motor instead (see Q3). — [V1 Engineering Docs, docs/electronics/steppers.md, primary (maker docs)](https://github.com/V1EngineeringInc/V1EngineeringInc-Docs/blob/master/docs/electronics/steppers.md)
- Forum (V1E, user gef77100) claims: series raises "rising time", so "the average current lower and torque lower" at speed. The rule given is that twice each motor's rated phase voltage must stay below the supply minus 5 V, so at 12 V each motor must be under 3.5 V. For parallel, both motors should be "from the same batch", their summed current must be under the driver's maximum, and the wire lengths must be kept equal. — [V1E forum "Parallel vs series on your steppers", forum](https://forum.v1e.com/t/parallel-vs-series-on-your-steppers/4584/44)
- Forum (Easel/X-Carve): early X-Carves paralleled both Y motors on one gShield (DRV8818) channel. One poster says each motor then gets "roughly half the current that the driver would normally supply to one motor", and that one motor must have one coil pair reversed. — [Easel forum "Y axis two stepper drivers or one?", forum](https://forum.easel.com/t/y-axis-two-stepper-drivers-or-one/9998)
- Forum claim: "Wiring two motors to the same port oftentimes results in resonance problems between the two motors resulting in motor stalls." — [Onefinity forum "Two stepper motors on one driver", forum/snippet](https://forum.onefinitycnc.com/t/two-stepper-motors-on-one-driver/2140)
- Masso forum: without a second sensor, you "have to wire the B axis driver in parallel to the Y axis driver and remove slaving". That is two drivers on one signal, not two motors on one driver. — [Masso forum, forum/snippet](https://forums.masso.com.au/threads/repeatability-homing-sensors-and-is-auto-squaring-slaved-b-axis-always-best.2142/)

### Inferences
- Two identical motors in series on one driver: the current through each is the set current, so low-speed torque per motor is unchanged. Resistance and inductance double, so the corner speed (∝ V/(L·I)) roughly halves at the same supply voltage. By Gecko's power ∝ V/√L, a series pair needs about twice the supply voltage to keep each motor's high-speed torque. This agrees with V1's "slightly less top speed" (derived from Gecko).
- Two motors in parallel: the driver regulates the *sum* of the currents. Set to one motor's rating, each motor gets about half, so low-speed torque is about half (torque ∝ current below saturation). Set to twice the rating, each gets full current only if the two branches have matched resistance and inductance. A stalling or back-driven motor makes back-EMF unequal and shifts current between branches (derived; consistent with the forum claims above).
- Either way, both motors share one step count, so the controller cannot home them separately. Squareness then rests on mechanical hard stops or manual squaring (Shapeoko 3 procedure, Q3). For aicad, "one driver, two motors" should be a declared architecture that disables any auto-square claim. It should also add a check: series → corner speed ×½ at the declared supply; parallel → driver current ≥ 2× motor current.

### Gaps
- No first-party Geckodrive or Leadshine statement found that explicitly forbids or permits two motors on one output. The Gecko "unpredictable" claim is a dealer's forum post. The geckodrive.com FAQ was not retrieved.
- No measured torque-speed curves for two motors in series vs one motor on the same driver were found.

---

## Q2. Two drivers sharing one step/direction signal

### Takeaway
One driver per motor, with both drivers fed the same step and direction pulses, is the most common baseline in maker machines. It keeps full current and speed in each motor, and the motors still cannot be homed separately. Its electrical cost is fan-out: each opto-isolated input draws about 7–16 mA. Its failure mode is that a slip on one side goes unseen.

### Cited Findings
- grbl's dual-axis feature "works by cloning an axis step output onto another pair of step and direction pins". The clone "must share the same settings (step/mm, max speed, acceleration) as the parent motor. This is NOT a feature for an independent fourth axis. Only a motor clone." — [grbl config.h, primary](https://github.com/gnea/grbl/blob/master/grbl/config.h)
- FluidNC wiki (mirror): classic Grbl "ganging" was possible only "by driving two motors from the same driver or by sending the same step and direction signal to two drivers"; FluidNC's independent motors "permit 'auto-squaring'". — [FluidNC wiki mirror (Longus fork), snippet](https://github-wiki-see.page/m/Longus/FluidNC/wiki/FluidNC-Homing)
- TinyG maps two motors to one axis (`$2ma=1`, `$3ma=1`). Their travel per revolution and microsteps "MUST BE THE SAME", and one motor's polarity is reversed (`$3po=1`) because "the 2 motors are facing each other". The page gives no homing or squaring guidance. — [TinyG wiki "Dual Gantry Configuration", primary](https://github.com/synthetos/TinyG/wiki/Dual-Gantry-Configuration)
- Leadshine DM542E logic input current is **7 / 10 / 16 mA** (min / typ / max). Inputs are opto-isolated, 5 V or 24 V. — [Leadshine DM542E manual, primary](https://www.leadshine.com/upfiles/downloads/d5375bf4c28b5c75b2d150c9762781c9_1651052967281.pdf)
- Sienci staff (Chris, "chrismakesstuff"): the SuperLongBoard has "two separate drivers controlling two separate motors" with "two distinct signals from the STM MCU", but stock firmware sends identical signals so they "mirror each other". — [Sienci forum "Auto-squaring on the SLB", forum (staff)](https://forum.sienci.com/t/auto-squaring-on-the-slb/13753)
- Onefinity: "By default, the two Y Axis steppers of the Onefinity are controlled by separate drivers"; the stock controller does not auto-square, and users fit Masso G3 or Acorn controllers to get it. — [Onefinity forum "Aftermarket controller homing", forum/snippet](https://forum.onefinitycnc.com/t/aftermarket-controller-homing/11444)
- Carbide 3D Shapeoko: Y1 and Y2 have their own plugs on the board and turn in opposite directions ("Y2 axis has reverse polarity from Y1"). Squaring is mechanical (Q3). — [Carbide 3D community, forum/snippet](https://community.carbide3d.com/t/y-motors-moving-in-opposite-directions/3733)
- Forum suggestion for a Gecko G540 (four channels): "parallel the Y axis control signals to two inputs on the G540", which gives "the independent motors required by Gecko". — [Masso forum G540 thread, forum/snippet](https://forums.masso.com.au/threads/how-to-slave-y-axis-and-add-rotary-using-a-gecko-g540-on-a-4-axis-masso.1279/)
- grbl advises keeping the motors always enabled, "to ensure the gantry stays square with the $1=255 setting". — [grbl config.h, primary](https://github.com/gnea/grbl/blob/master/grbl/config.h)

### Inferences
- Two DM542E-class inputs on one controller pin draw 14–32 mA (derived from 7–16 mA each). That is near or over what many microcontroller GPIOs should source, so a buffer or a board with a dedicated cloned output (grbl's cloned pins, grblHAL's ganged outputs) is the safe pattern.
- Shared signals give each motor full current and voltage. Torque per motor is then the motor's own curve, which is better than either one-driver option. But each driver independently integrates whatever slip its motor suffers, so a lost step on one side becomes a permanent squareness error until the next squaring (Q5).
- Disabling motors at idle lets the gantry be pushed out of square by hand or by a cable chain's spring force. aicad's control model should record "hold current on" as part of the squareness assumption.

### Gaps
- No primary source found for maximum GPIO source current of typical controller MCUs (ATmega328P, ESP32, STM32) to turn fan-out into a check.
- Shapeoko's exact board architecture (separate driver chips for Y1/Y2 vs one chip) was not confirmed from a Carbide 3D document.

---

## Q3. Ganged and slaved axes in each controller, and the auto-squaring procedures

### Takeaway
Every current controller does the same thing. It drives both sides toward their own switches together, stops each side as its switch trips, backs both off and locks them together. It then applies a per-side offset to correct switch placement, and alarms if the second switch does not trip within a fail distance. They differ in naming, in whether a single shared switch is allowed, and in limits: grbl/grblHAL abort if the second switch hasn't tripped within clamp(5% of the other axis's travel, 2.5, 25) mm, Avid's CNC12 routine errors above 0.500 in, and a Masso forum post reports a 10 mm back-off limit.

### Cited Findings
**grbl 1.1 (gnea/grbl)**
- The dual-axis feature "is primarily for the homing cycle to locate two sides of a dual-motor gantry independently, i.e. self-squaring. This requires an additional limit switch for the cloned motor. To self square, both limit switches on the cloned axis must be physically positioned to trigger when the gantry is square." It supports only X or Y (`DUAL_AXIS_SELECT`) and needs about 400 bytes of flash. On an Uno, the clone's switch must share the Z limit pin, and Z must home in a separate cycle. — [grbl config.h, primary](https://github.com/gnea/grbl/blob/master/grbl/config.h)
- Fail guard: "To prevent the homing cycle from racking the dual axis, when one limit triggers before the other due to switch failure or noise, the homing cycle will automatically abort if the second motor's limit switch does not trigger within the three distance parameters". The parameters are `DUAL_AXIS_HOMING_FAIL_AXIS_LENGTH_PERCENT 5.0` (% of the *other* axis's max travel), `..._DISTANCE_MAX 25.0` mm and `..._DISTANCE_MIN 2.5` mm. — [grbl config.h, primary](https://github.com/gnea/grbl/blob/master/grbl/config.h)
- Warning: "Make sure to test the directions of your dual axis motors! ... Motors moving in opposite directions can cause serious damage to your machine!" — [grbl config.h, primary](https://github.com/gnea/grbl/blob/master/grbl/config.h)

**grblHAL**
- Compile options are `X_GANGED`, `X_AUTO_SQUARE` (and the same for Y and Z) "If the selected board map supports more than three motors". `*_GANGED_LIM_MAX` lets the ganged motor's limit input act as a max-travel switch. — [grblHAL STM32F4xx my_machine.h, primary](https://github.com/grblHAL/STM32F4xx/blob/master/Inc/my_machine.h)
- `ASYMMETRIC_GANGING` / `ASYMMETRIC_AUTO_SQUARE` are "To be used when the screw pitch is not equal. The highest numbered axis is claimed for the second motor." — [grblHAL core config.h, primary](https://github.com/grblHAL/core/blob/master/config.h)
- Settings: `$8` "Ganged axes direction invert" (inverts the second motor's direction). Per-axis "dual axis offset" (`Setting_AxisAutoSquareOffset` = base 100 + 7×10, i.e. `$170`/`$171`/`$172` for X/Y/Z) in mm, range −10 to 10, described as "Offset between sides to compensate for homing switches inaccuracies". `$347` "Dual axis length fail" (percent, default 5.0), `$348` fail min (default 2.5 mm) and `$349` fail max (default 25.0 mm), with the same abort logic as grbl. — [grblHAL core settings.h](https://github.com/grblHAL/core/blob/master/settings.h), [settings.c](https://github.com/grblHAL/core/blob/master/settings.c), [config.h, primary](https://github.com/grblHAL/core/blob/master/config.h)
- Sienci's experimental SLB auto-squaring firmware (5.0.5b, January 2025) has "very little testing" and "voids the warranty". Setup puts Y1's motor and switch on one side and Y2's on the other, then uses `$171` for sensor misalignment ("positive offset to Y2"). — [Sienci forum, forum (staff)](https://forum.sienci.com/t/auto-squaring-on-the-slb/13753)

**FluidNC**
- "Axis squaring uses 2 homing switches to make sure the axis is squared during homing. It requires 2 motors and a separate switch input for each side." FluidNC calls its method "stress free": "no side will move without the other if it does not have to. If your axis starts out square, it will never be pulled out of square (stressed) during the squaring." — [FluidNC wiki "Homing" (mirror), primary-mirror](https://github-wiki-see.page/m/Longus/FluidNC/wiki/FluidNC-Homing)
- "Ganged Motors with One Switch Input: This configuration is not allowed in FluidNC." Switches go under `motor0:`/`motor1:` (`limit_neg_pin`, `limit_pos_pin`, `limit_all_pin`). Misaligned switches are compensated by giving each motor a different `pulloff_mm`. `$limits` shows switch states live (lower case for motor0, upper case for motor1). — [FluidNC wiki "Homing" (mirror)](https://github-wiki-see.page/m/Longus/FluidNC/wiki/FluidNC-Homing)
- Note: the official wiki (wiki.fluidnc.com) refused connections on 2026-10-13; these quotes come from a GitHub fork's wiki rendered by github-wiki-see.page.

**LinuxCNC (2.8+)**
- Gantry kinematics: trivkins with duplicated letters, e.g. `coordinates=xyyzw kinstype=B` assigns "y==joint1 AND joint2" and "illustrates a gantry configuration that uses duplicated coordinate letters". `kinstype=B` (BOTH) "enables support for unambiguous, independent jogging of each individual joint". — [LinuxCNC kins(9), primary](https://linuxcnc.org/docs/html/man/man9/kins.9.html)
- Homing: "Negative HOME_SEQUENCE values indicate that joints in the sequence should synchronize the final move to [JOINT_n]HOME by waiting until all joints in the sequence are ready." "Joint mode jogging of joints having a negative HOME_SEQUENCE is disallowed. In common gantry applications, such jogging can lead to misalignment (racking)." — [LinuxCNC homing configuration, primary](https://linuxcnc.org/docs/html/config/ini-homing.html)
- The difference between simultaneous and synchronised homing: in synchronised homing "all synchronized joints wait at each home switch trigger event until all of the synchronized joints have triggered their switches, then they all move to their final home position together". Per-joint `HOME_OFFSET` then sets each side's position. — [LinuxCNC homing configuration, primary (via search excerpt)](https://linuxcnc.org/docs/html/config/ini-homing.html)
- "A gantry machine with one motor on each of two of the axes, and two motors on the third axis, has 4 joints." — [LinuxCNC INI configuration, primary](https://linuxcnc.org/docs/html/config/ini-config.html)

**Mach4 (with MachMotion/HiCON) and Mach3**
- Mach4 slave alignment has two configurations. (1) "Independent Master-Slave Home" on both motors, so each homes to its own switch, with master "slave misalignment" = 0 and the slave's value set "to the offset needed to square the gantry" (motor units; positive or negative). (2) A shared switch input with the same offset mechanism. Bug warning: "the slave misalignment amount gets rounded once the Mach software has been closed." — [MachMotion support, primary](https://support.machmotion.com/books/software/page/aligning-slave-axis-gantry---mach4)
- HiCON variant: each side homes independently and "for all practical purposes, they are not slaved during homing"; "The Home position is not set when the switch activates, but when it deactivates as it's backing off". — [MachMotion support (HiCON), primary via snippet](https://support.machmotion.com/books/software/page/aligning-slave-axis-gantry-hicon-mach4)
- Mach3: "You need two switches for Mach3 to square the gantry". Ethernet SmoothStepper users report squaring "with no problems". — [mycncuk / machsupport threads, forum/snippet](https://www.mycncuk.com/archive/index.php/t-5770.html)

**Masso (G3)**
- "Each motor on the dual-drive axis is connected to a separate axis output, such as Y and B, and each motor has its own homing sensor"; otherwise "a homing alarm will occur". "each motor moves independently until its sensor triggers. The first motor to reach its sensor stops and waits for the second. Once both have found their sensors, they back off and lock together as a single axis." "the relative position of the two sensors determines the squareness of the axis". "pull-off distance can be used for small corrections, but it forces the axis out of square and back into square on every homing cycle, so use it only for minor adjustments." — [Masso docs, Homing quick-start, primary](https://docs.masso.com.au/quick-start-guides/homing)
- Forum: Masso backs each side off its sensor, and "this must happen within 10mm or it will alarm". Switches "in series on the same input" do not auto-square. Motor tuning must be identical because during homing they "run independently". — [Masso forum, forum/snippet](https://forums.masso.com.au/threads/repeatability-homing-sensors-and-is-auto-squaring-slaved-b-axis-always-best.2142/)

**Centroid CNC12 (Acorn/Avid)**
- Avid's CNC12 auto-squaring homes Y1 and Y2 to their own sensors with back-and-forth settling moves. It raises "the gantry is 0.500 inches out of square during squaring step" when the mismatch exceeds 0.5 in. In the cited case the cause was a mis-wired Y2 sensor, and Avid staff noted "the software caught the error". On steppers Avid uses "a special homing script" (snippet). — [Avid CNC forum, forum](https://forum.avidcnc.com/t/seeing-an-error-stating-the-gantry-is-over-0-500-inches-out-of-square-during-squaring-step/4725); [Avid CNC12 auto squaring thread, snippet](https://forum.avidcnc.com/t/cnc12-v5-22-auto-squaring/4417)

**V1 Engineering (Marlin dual endstops; LowRider/MPCNC)**
- Needs "independently wired steppers (5 driver control board)". Auto-squaring "will square the axis, then do it again slower to account for any initial endstop offsets due to the skew". `M666` offsets the home position (for example `M666 X0.72`). Squareness is verified by "measuring the diagonals of the largest rectangle you can mark". It promises "repeatability on the order of your endstops resolution, even after powering off", and squaring "runs automatically any time your home". — [V1 Engineering docs "Dual endstops", primary (maker)](https://docs.v1e.com/electronics/dual-endstops/)

**Mechanical squaring without switches (Shapeoko 3)**
- Carbide 3D's assembly guide squares the frame, not the drives. Loosen all 36 structural screws, "HOLD the X-rail FORWARD, bringing both Y-carriage plates squarely into contact with the front endplate", tighten in numbered order, then repeat at the rear. The guide warns that moving the gantry by hand with power off "push[es] electricity back through the board". — [Carbide 3D Shapeoko 3 assembly guide, Step 9, primary](https://carbide3d.com/files/pdf/shapeoko3_assembly.pdf)

### Inferences
- The common algorithm, which aicad can model as a declared procedure: (1) drive both sides toward their switches together; (2) stop each side at its own trigger, while the other continues; (3) abort if the second trigger has not come within a fail distance; (4) back both off (some set position at release, not at trigger); (5) apply per-side offsets; (6) lock together. Requirements to check: two drivers with independent step outputs, two switch inputs, switches on the same end, and a stated offset range (grblHAL ±10 mm).
- grbl and grblHAL fail distance for router sizes is clamp(5% × other-axis travel, 2.5, 25) mm (derived). For 40, 300, 500 and 1000 mm of other-axis travel this gives 2.5, 15, 25 and 25 mm. That is coarse: it catches a dead switch, not a degree of racking.
- FluidNC's "stress free" rule (no side moves without the other unless needed) and Masso's warning that unequal pull-offs force the axis out of square and back on every home point the same way. Fix switch placement mechanically, and use software offsets only for sub-millimetre trims.
- Auto-squaring restores squareness only at homing. Between homes, squareness depends on neither side slipping (Q5).

### Gaps
- No official Mach3 documentation was retrieved; Mach3 statements are forum-only.
- Masso's 10 mm back-off limit is a forum claim; the docs page did not state it.
- No controller documentation states the squareness *accuracy* of auto-squaring. V1 says "endstop resolution", but no maker publishes a number for switch repeatability.

---

## Q4. What happens when one side loses steps, and how it is detected

### Takeaway
An open-loop stepper that is overloaded slips whole electrical cycles: four full steps, 7.2° on a 1.8° motor. On a two-motor gantry this becomes a permanent offset between the sides: 0.8 mm per slip on a GT2-20T belt, 0.16 mm on an 8 mm-lead screw. The rails over-constrain the beam, so the leading motor then fights the lagging one, and the error can grow until something binds or stalls. Open-loop electronics cannot see this. It is caught only by re-homing (auto-square fail limits), by closed-loop drives (following-error alarms) or by stall-detect fault outputs.

### Cited Findings
- Donald Labriola (QuickSilver Controls) in Machine Design: step loss happens when "the peak instantaneous torque available may not be sufficient to keep the rotor within ±180 electrical degrees"; "the system slips into the adjacent cycle of the error-torque sine wave" and "the stepper, in effect, has just lost four steps", there being "four full steps per electrical rotation". "Servo systems pick up on the resulting error right away, but open-loop systems don't." — [Machine Design, Labriola, primary (industry author)](https://www.machinedesign.com/motors-drives/article/21833271/why-openloop-steppers-lose-steps-and-how-to-solve-the-problem)
- The static torque of a stepper "is approximately a sinusoidal function of the rotor displacement", with electrical angle θe = N_R·θm (N_R rotor teeth). — [US patent 4215302, snippet](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/4215302)
- Dual-drive gantries: "difficulties in maintaining complete synchronisation in movement along the parallel axes can cause deformation in the beam and lead to deteriorated accuracy of the end effector", arising "due to the different characteristics of the dual drives or the variational load distribution when loads moving along the gantry". — [Yuan, Manzie, Gan et al., IEEE CCTA 2019, primary](https://research.chalmers.se/publication/540216/file/540216_Fulltext.pdf)
- Patent US5402691 (R.D. Corporation, 1993) on two synchronous motors: "it is extremely difficult, if not impossible, to maintain two motors acting in unison through rapid acceleration and deceleration". — [Google Patents US5402691A, primary](https://patents.google.com/patent/US5402691A/en)
- Forum (mycncuk "Preventing racking?"): motors that "don't have enough torque to hold position during deacceleration or hard acceleration" get "pushed along through inertia" and lose steps. This "accumulates over the course of a job to the point where the racking effect stalls the gantry". Suggested remedies: de-tune and run below the corner speed; drives with stall detection (Leadshine AM882) whose fault output is tied into the E-stop; hybrid servos that "fault if greater than set parameters"; dual home switches; and encoder plugins for Mach3 that "e-stop if motors get out of sync". — [mycncuk forum, forum](https://www.mycncuk.com/archive/index.php/t-6366.html)
- Homing-time detection: grbl/grblHAL abort homing if the second switch is not reached within the fail distance (Q3). Masso alarms if the back-off exceeds 10 mm (forum). CNC12 errors at 0.500 in out of square. — [grbl config.h](https://github.com/gnea/grbl/blob/master/grbl/config.h); [Avid forum](https://forum.avidcnc.com/t/seeing-an-error-stating-the-gantry-is-over-0-500-inches-out-of-square-during-squaring-step/4725)
- LinuxCNC `FERROR`: "If the difference between commanded and sensed position exceeds this amount, the controller disables servo calculations, sets all the outputs to 0.0, and disables the amplifiers". `MIN_FERROR` sets a tighter limit at low speed, ramping between them. — [LinuxCNC INI configuration, primary](https://linuxcnc.org/docs/html/config/ini-config.html)
- Delta ASDA-A2 gantry function: "When the position deviation error exceeds the allowable value in the specifications, the alarm will occur and stop the system operation." "If the moving speeds of these two axes are quite different, the mechanical system may be damaged." — [Delta FAE-028 application case (2009), primary](https://filecenter.deltaww.com/appcenter/download/fae_028_en.pdf)

### Inferences
- Slip quantum (derived, 1.8° motor, 4 full steps = 7.2° = 1/50 rev):

  | Drive per side | one full step | one slip (4 steps) | out-of-square over a 600 mm span |
  |---|---|---|---|
  | GT2 20T pulley (40 mm/rev) | 0.200 mm | 0.800 mm | 1.33 mm/m (4.6 arcmin) |
  | GT2 16T (32 mm/rev) | 0.160 mm | 0.640 mm | 1.07 mm/m |
  | HTD-3M 20T (60 mm/rev) | 0.300 mm | 1.200 mm | 2.00 mm/m |
  | 4 mm lead screw | 0.020 mm | 0.080 mm | 0.13 mm/m |
  | 5 mm lead screw | 0.025 mm | 0.100 mm | 0.17 mm/m |
  | 8 mm lead screw | 0.040 mm | 0.160 mm | 0.27 mm/m |
  | 10 mm lead screw | 0.050 mm | 0.200 mm | 0.33 mm/m |

  A single slip on a belt-driven side already exceeds a 0.1 mm working tolerance (an assumed tolerance, not sourced). Screws reduce it 5–10× but do not remove it.
- Static lag without slipping (derived from the sinusoidal torque curve, T = T_H·sin(90°·θ/1.8°)): when the load splits unevenly between the sides, each motor sits at a different load angle. At 80%/20% of holding torque the lags are 1.06° and 0.23°, a 0.83° difference: 0.09 mm on GT2-20T and 0.019 mm on an 8 mm lead. At 60%/40% the difference is 0.27° (0.03 mm on GT2-20T). This is a load-dependent, elastic racking that recovers when the load is removed.
- Stepper small-angle stiffness k ≈ (π/2)·T_H/θ_step = 50·T_H N·m/rad for a 1.8° motor (derived from the sine law). That is 63, 95 and 150 N·m/rad for T_H = 1.26, 1.9 and 3.0 N·m. It is a usable default for the "stepper holding stiffness" gap in the stiffness report (labelled "derived from sine law, not measured"; real motors at microstep positions and under current reduction will be softer).
- LinuxCNC's FERROR (and grbl's absence of any) can only see lost steps when there is real position feedback. With open-loop stepgen, the "sensed" position is the commanded step count (derived from how stepgen works; not stated in the cited text).
- For aicad: a check "each side's peak demand ≤ its pull-out torque / margin" is the only protection an open-loop design has. The report should state the slip quantum and its squareness consequence, and flag "re-home before each job" as the recovery assumption.

### Gaps
- No measured data were found on how often desktop routers lose steps on one side, or on how racking force grows after a slip, for a given rail spacing and beam stiffness.
- No primary source found for Trinamic StallGuard (sensorless stall detection) being used for gantry sync detection on routers.
- No primary source for the Leadshine AM882 stall-detect output (forum only).

---

## Q5. Closed-loop steppers and servos on gantries

### Takeaway
Closed-loop steppers and servos turn a silent slip into a correction or a fault. The drive tracks a following error against an allowed limit and raises an alarm output, which must be wired back to the controller's fault or E-stop input. Industrial servo drives add gantry synchronisation, with a deviation alarm between the two axes. Closed loop does not square the gantry by itself: homing still needs two switches, or an index per side.

### Cited Findings
- Leadshine CS-series closed-loop drives: PR5 "Allowed Max Position Following Error Pulses — used to set the allowed maximum pulse number of position errors". PR6 configures the digital output as "ALM" (fault output, default on CS-D403/CS-D508), as "In Position" or as "Brake". PR7 sets the control mode: "0" open loop, "2" closed loop (default). PR18 allows clearing the following error with the enable input (default yes). The encoder resolution parameter is 4× the encoder lines (e.g. 4000 for 1000 lines). — [Leadshine CS Series Software Manual V3.1, primary](https://www.leadshine.com/upfiles/downloads/14419125f0bab74945cb1577be162c56_1665570154673.pdf)
- Delta ASDA-A2 offers a built-in gantry synchronisation function driven by one axis's pulse train, alarming when the position deviation exceeds the allowed value. Delta contrasts this with Japanese brands, where the function "is provided within the PLC". — [Delta FAE-028, primary](https://filecenter.deltaww.com/appcenter/download/fae_028_en.pdf)
- Industrial dual-drive gantries are modelled as translation plus yaw with a torsional spring at the beam joints. In a 1.5 m-beam laser machine (ANCA Motion data) the anti-resonance moved "from approximately 47 Hz to 45 Hz as the X-axis motor is moved from 0 to 66 cm along the gantry beam". — [Yuan et al. 2019, primary](https://research.chalmers.se/publication/540216/file/540216_Fulltext.pdf)
- The literature on high-stiffness gantries: "the first eigenmode (yaw mode) is mostly dominated by the stiffness of the guiding system, and this mechanical eigenfrequency limits the control bandwidth". Compliant joints are used to "mechanically decouple the parallel-acting actuators". — [Pohlmann et al., JME 2020 (compliant joints), primary via snippet](https://yadda.icm.edu.pl/baztech/element/bwmeta1.element.baztech-e48f6fc0-4e16-4901-84bd-aa709aedfed2/c/2_Pohlmann_Compliant_JME_2020_3.pdf)
- Labriola: servo systems detect the error "right away". — [Machine Design, primary](https://www.machinedesign.com/motors-drives/article/21833271/why-openloop-steppers-lose-steps-and-how-to-solve-the-problem)
- Oriental Motor's sizing reference uses a *lower* safety factor for its closed-loop αSTEP (1.5–2) than for open-loop RK steppers (2). It also allows a higher load-to-rotor inertia ratio: 30 for αSTEP vs 10 maximum for RK. (The dash in "1.5–2" was lost in PDF extraction and the table reads "1.52"; the text elsewhere reads "Usually, a motor can operate at the safety margin of 1.5–2 or more.") — [Oriental Motor General Catalog 2003/2004, Technical Reference F-6, primary (copy)](https://alaakhamis.org/teaching/SPC418/reading/Motor%20Sizing%20Calculations.pdf)
- Forum claim: on a closed-loop pair, "the shaft encoders control motor positioning, and on opposite ends of the same shaft they will fight each other" (relevant if two closed-loop motors are rigidly coupled, as with a cross shaft). — [LinuxCNC forum "driving 2 steppers on the same axis", forum/snippet](https://forum.linuxcnc.org/38-general-linuxcnc-questions/30093-driving-2-steppers-on-the-same-axis)

### Inferences
- For a hobby controller (grbl/grblHAL/FluidNC) feeding two closed-loop stepper drives on shared or cloned step/dir, the drive corrects transient slips internally. A slip too large to correct (following error > PR5) must reach the controller via ALM → a fault, E-stop or limit input. Otherwise the drive disables and the other side keeps moving, which is a racking crash. aicad should treat "closed loop" as satisfying the sync check only when the alarm path is declared.
- Closed loop allows a smaller torque margin (1.5–2 vs 2 per Oriental), but it does not remove the uneven load split (Q6).
- Two closed-loop motors rigidly tied (cross shaft or very stiff gantry) can fight each other if their encoders disagree (forum). With independent sides on rails this is the intended coupling: each loop holds its own side.

### Gaps
- The default value of Leadshine's PR5 (following-error limit) was not found in the manual.
- No maker build (PrintNC, Avid) documentation was retrieved stating its closed-loop or servo practice on dual-drive Y. A PrintNC wiki search returned nothing usable.
- No data were found on yaw-mode frequencies of desktop routers.

---

## Q6. Torque sizing: does each motor carry half the gantry?

### Takeaway
No. Each motor carries half only when the head (carriage, Z and spindle) is centred. With the head at one end, the near motor carries about half the beam plus nearly the whole head inertia, and nearly all the cutting force: for typical desktop proportions 60–66% of the gantry's inertial load and 88–92% of the cut force (derived). Size each side for the worst case, (m_beam/2 + m_head)·a + F_cut + that side's friction, then apply a margin: 1.5–2 closed loop, 2 open loop (Oriental Motor), and 2–2.5 in a vendor blog.

### Cited Findings
- Yuan et al.'s dual-drive gantry model (rigid beam, drives at ±L about the centre, head of mass Me at x̄m, total mass Mt) gives two coupled equations: translation, Mt·ÿN + Me·x̄m·θ̈ = ky·(i1 + i2), and yaw, Me·x̄m·ÿN + J·θ̈ + 2·by·L·θ̇ + 2·kr·θ = ky·L·(i2 − i1). Here J(x̄m) = J0 + Me·x̄m², and kr is the joint torsional stiffness. — [Yuan et al. 2019, primary](https://research.chalmers.se/publication/540216/file/540216_Fulltext.pdf)
- Oriental Motor: "Required Torque = (Load Torque + Acceleration Torque) × Safety Factor". Reference safety factors are αSTEP 1.5–2 and RK series 2; "Look for a margin of safety of 2 times" in its worked examples, and "Usually, a motor can operate at the safety margin of 1.5–2 or more". "Check that the required torque falls within the pull-out torque of the speed-torque characteristics." — [Oriental Motor Technical Reference, primary (copy)](https://alaakhamis.org/teaching/SPC418/reading/Motor%20Sizing%20Calculations.pdf)
- A vendor blog claims "CNC router builders worldwide consistently over-specify stepper torque by 50–100%" and recommends multiplying required torque by "2.0–2.5", citing voltage drop, temperature and motor-to-motor variation. — [Zbotic blog, blog](https://zbotic.in/stepper-motor-for-cnc-router-torque-requirements-selection-guide/)
- Forum rule of thumb (2007-era CAD_CAM_EDM_DRO): a 0.5 in-lead ball screw gives "about .71 pounds of force for each oz-in of stepper torque", so a 400 oz-in stepper gives about 284 lb before stall, but "torque on a stepper drops off at speed, so you would have to look at the torque curves". — [Yahoo CAD_CAM_EDM_DRO archive, forum](https://buildbotics.com/archive/cad_cam_edm_dro/messages/68322.html)
- Gecko: the speed-torque curve is flat to the corner speed and then falls (constant power). Size against the curve at the cutting and rapid speeds, not against holding torque. — [Gecko Step Motor Basics, primary](https://www.forum.linuxcnc.org/media/kunena/attachments/28339/Step_motor_basics.pdf)

### Inferences
- From Yuan's yaw equation with θ̈ = 0 (both sides kept in step): F2 − F1 = Me·x̄m·a/L and F1 + F2 = Mt·a. Hence F_near = Mt·a/2 + Me·x̄m·a/(2L): the lever rule. With the head at a drive (x̄m → L), F_near = (Mt − Me)·a/2 + Me·a (derived).
- Worked shares (derived; head centre inset e from the near drive, drive spacing s):

  | Beam + carriages m_b | Head m_h | s | inset e | near-side share of inertia | near-side share of cut force |
  |---|---|---|---|---|---|
  | 4 kg | 1.5 kg (trim router) | 400 mm | 50 mm | 0.60 | 0.875 |
  | 6 kg | 2 kg | 600 mm | 60 mm | 0.60 | 0.90 |
  | 6 kg | 4 kg (1.5 kW spindle class) | 600 mm | 60 mm | 0.66 | 0.90 |
  | 10 kg | 6 kg | 1000 mm | 80 mm | 0.66 | 0.92 |

- Sizing rule for aicad: per side, F_side,max = (m_b/2 + m_h·(1 − e/s))·a + F_cut·(1 − e/s) + μ·(side's normal load) + (the side's own drag-chain/cable force if the chain runs on one side only). Convert to torque through the drive (screw: T = F·l/(2π·η); belt: T = F·r). Check against the pull-out torque at the speed of each move type, times a margin of 2 for open loop (1.5 for closed loop). Charging each motor with the *whole* gantry mass, which aicad does today, is conservative for inertia (factor ~1.5–1.7 vs the true worst case) and roughly right for cutting force. Charging each with *half*, the naive fix, under-sizes the near side by 17–24% for inertia (0.5 vs 0.60–0.66) and 43–46% for cut force (0.5 vs 0.875–0.92).
- Dynamic yaw: when the head is off centre, accelerating the gantry also excites yaw (Me·x̄m·ÿN term). With finite joint/rail yaw stiffness kr, the far side lags elastically even if neither motor slips. That is the "racking" the after-probes noted, and it scales with head mass × offset × acceleration (derived from Yuan's equation).

### Gaps
- No maker (Shapeoko, LongMill, Onefinity, Avid, PrintNC) publishes its Y-motor sizing calculation or states the load share it assumed.
- No measured per-side current or torque data from a desktop router with the head at one end were found.
- Typical desktop-router cutting forces are in the prior report and are not repeated here.

---

## Q7. The mechanical alternative: one motor and a cross shaft

### Takeaway
One motor driving both sides through a cross shaft cannot lose sync by slipping: a slip moves both sides. It does allow elastic lag, as the shaft winds up under the torque sent to the far side, and the shaft adds inertia and a whirl-speed limit. Patents name both problems: distortion "as speed increases" causes binding, and shaft mass causes a "trailing effect". For desktop spans the windup is small with a stiff tube (≤0.03 mm per N·m at the belt for a 20×2 aluminium tube at 1 m). A thin solid shaft (8 mm steel, 1 m) gives ~0.2 mm per N·m at a GT2 pulley, and its whirl speed (~970 rpm) sits below screw-drive speeds.

### Cited Findings
- Patent US5402691 (R.D. Corporation, filed 1993-09-13): "Another solution is to use a single motor coupled by a shaft to drive assemblies at each end of the 'Y' support. The problem with this solution is that as speed increases the torque exerted causes distortion of the shaft such that the ends of the 'Y' support are no longer moved in unison and binding occurs." — [Google Patents US5402691A, primary](https://patents.google.com/patent/US5402691A/en)
- Patent US12403549B2 (Makeblock; filed 2021-10-26; laser/CNC machine): "using a single y-motor ... can negatively impact performance"; "the shaft ... has mass that tends to produce a trailing effect on the positioning of the gantry ... This torque can both (i) limit the speed at which the gantry assembly ... can move ... and/or (ii) reduce the alignment precision." It also notes that two y-motors "must operate in a closely coordinated manner". — [Google Patents US12403549B2, primary](https://patents.google.com/patent/US12403549B2/en)
- igus's own XYZ gantries (e.g. DLE-RG-0014, 500×500×200 mm) use "a main shaft made of aluminium AWMR-12 to mechanically synchronise" two drylin ZLW-1040 belt axes, driven by one stepper. — [igus DLE-RG-0014 datasheet (GlobalSpec), snippet](https://datasheets.globalspec.com/ds/igus-gmbh/dle-rg-0014/bbfafd30-e2ea-4fd0-95ff-007a57462151)
- Festo sells KSK connecting shafts for parallel axes in nominal lengths of about 200–2000 mm (size-dependent). — [Festo KSK listings, snippet](https://bspautomation.com/brand/festo/ksk-80-800)
- Forum claims: for a single motor with a cross shaft, make sure "the crosshaft is large enough diameter ... to avoid problems with torque windup", and "for gantries over 1 meter in length, it's recommended to drive both sides". — [OpenBuilds post 64853](https://openbuilds.com/goto/post?id=64853) / [mycncuk thread 9064](https://www.mycncuk.com/threads/9064-New-build--input-comments-appreciated?p=72326), forum/snippet; the search excerpt did not say which thread holds which sentence
- Material constants: mild steel E ≈ 30.7 Mpsi (≈212 GPa), G ≈ 11.9 Mpsi (≈82 GPa) — [Missouri S&T steel properties, primary (course notes)](https://web.mst.edu/jthomas/classes/2211/lessons/hardness/materials/st_properties.html). EN AW-6063: E = 69 GPa, G = 26 GPa — [Hydro EN AW-6063 datasheet, primary](https://hydro.com/globalassets/08-about-hydro/hydro-worldwide/austria/nenzing/alloy-data-sheets/hydro-en-aw-6063.pdf)

### Inferences
- Windup and whirl (derived; θ = T·L/(G·J); first pinned-pinned bending mode n_c = (30/π)·(π/L)²·√(E·I/(ρ·A)) rpm; steel G = 79.3 GPa, E = 207 GPa, ρ = 7850 kg/m³; Al G = 26 GPa, E = 69 GPa, ρ = 2700; T = 1 N·m delivered to the far side; motor at one end):

  | Shaft | L | GJ/L (N·m/rad) | windup (°/N·m) | far-side lag, GT2-20T | far-side lag, 8 mm lead | whirl speed |
  |---|---|---|---|---|---|---|
  | Ø8 steel | 0.6 m | 53 | 1.08 | 0.120 mm | 0.024 mm | 2690 rpm |
  | Ø8 steel | 1.0 m | 32 | 1.80 | 0.200 mm | 0.040 mm | 970 rpm |
  | Ø10 steel | 1.0 m | 78 | 0.74 | 0.082 mm | 0.016 mm | 1210 rpm |
  | Ø12 steel | 1.0 m | 161 | 0.36 | 0.039 mm | 0.008 mm | 1450 rpm |
  | 20×2 Al tube | 1.0 m | 241 | 0.24 | 0.026 mm | 0.005 mm | 3050 rpm |
  | 25×2 steel tube | 1.0 m | 1527 | 0.04 | 0.004 mm | 0.001 mm | 3950 rpm |

  Operating speeds: GT2-20T runs 250 rpm at 10 m/min and 500 rpm at 20 m/min. An 8 mm lead runs 1250 rpm at 10 m/min, and a 10 mm lead 1000 rpm. A 1 m solid Ø8–Ø12 steel shaft is therefore at or past its first whirl speed in a screw-driven gantry at ordinary rapids, but comfortable for belts. Tubes fix both windup and whirl.
- A thin cross shaft can be *softer* than the stepper itself. A Ø8×1 m steel shaft (32 N·m/rad) is a third of a 1.9 N·m stepper's ~95 N·m/rad small-angle stiffness (Q4). So "cross shaft = perfect sync" holds only if GJ/L ≫ 50·T_H.
- Motor position matters. With the motor at one end, the far side lags by T_far·s/(GJ). With the motor at the centre, each half carries its own side's torque over s/2, so the *difference* is (T_near − T_far)·(s/2)/(GJ): zero for a centred head and at most half the end-motor case (derived).
- With one motor carrying both sides, motor torque must cover the whole axis's worst case (Q6 shares sum to 1). The cross shaft, its bearings and the extra pulleys or screws add reflected inertia: J_shaft = ρ·π·(D⁴ − d⁴)·L/32. The tube that fixes windup also adds inertia, which is the patent's "trailing" mass.
- For aicad: a cross-shaft axis needs (a) a torsion check (far-side lag ≤ budget, with T_far from the Q6 split at worst head position), (b) a whirl check (n_max ≤ ~0.8·n_c, or whatever margin aicad uses for screw critical speed), (c) inertia added to the drive check, and (d) a coupling and bearing count. In return it drops the sync and auto-square requirements, though a single switch still homes it.

### Gaps
- No manufacturer (igus, Festo, Rexroth, Misumi) torsional-stiffness or maximum-speed table for connecting shafts was retrieved. Festo and igus data were seen only in search excerpts.
- No measured windup or lag data for a cross-shaft desktop router were found. The comparison with steppers is derived.
- Belt-stretch mismatch between the two sides' belts (the other source of differential lag in a belt cross-shaft design) was not researched here. The belt report covers belt stiffness.

---

## Q8. What this means for aicad's checks (synthesis for the writer)

### Takeaway
A two-drive axis needs three new pieces in aicad. (1) A declared synchronisation architecture with its requirements. (2) A per-side load split over carriage positions in place of the "whole gantry per motor" charge. (3) A squareness budget: slip quantum, elastic lag difference and cross-shaft windup, set against a tolerance.

### Cited Findings
- Architectures and their documented requirements (all from sources above):
  - **One driver, series**: no auto-square; corner speed falls (V1 docs; Gecko basics).
  - **One driver, parallel**: driver current must be 2× or each motor runs at about half (forum); avoid on resonance-compensating drives (forum, Gecko dealer).
  - **Two drivers, shared step/dir**: full torque per side; no auto-square; motors kept enabled (grbl); same steps/mm on both sides (grbl, TinyG).
  - **Two drivers, independent + two switches**: auto-square at homing. Fail distance clamp(5%, 2.5–25 mm) (grbl/grblHAL), per-side offset ±10 mm (grblHAL), per-motor pulloff (FluidNC), slave misalignment (Mach4), sensors per side (Masso, LinuxCNC negative HOME_SEQUENCE). Unequal pitch needs grblHAL's ASYMMETRIC_* option.
  - **Closed loop / servo**: following-error alarm wired to the controller (Leadshine PR5/PR6; LinuxCNC FERROR; Delta gantry alarm).
  - **Cross shaft**: no sync requirement; windup, whirl and inertia checks (patents; derived numbers).

### Inferences
- Proposed check outputs (derived from Q1–Q7):
  1. `drives.split`: per-side force and torque at the worst head positions (both ends), from mass and position, cut force and friction; margin per side ≥ 2 (open loop) or ≥ 1.5 (closed loop) against pull-out torque at speed.
  2. `drives.sync`: declared architecture → required parts (two switches, independent outputs, alarm wiring, supply voltage for series, driver current for parallel). Fail with the missing item named.
  3. `drives.square`: report (a) the slip quantum per side (lead/50 per slip) and its squareness over the span, (b) the elastic lag difference from the sine law at the worst split, and (c) cross-shaft windup and whirl margin. Compare against a user tolerance, printed as a band in line with the stiffness report's convention.
  4. Racking stiffness belongs in R2's compliance budget as the yaw spring kr (Yuan et al.'s model). With head mass × offset × acceleration as the yaw load, this joins the tip-deflection loop.
- The after-probes' gap (motors charged the whole gantry, no racking, no sync check) maps onto checks 1, 4 and 2 respectively.

### Gaps
- No standard or maker publishes an acceptable squareness tolerance for hobby routers. aicad will need a user-set default (for example derived from the part tolerance, as the stiffness report does for k ≥ F/δ).
