# W3: Electrics, the machine's power and its switches

**Status:** drafted 2026-10-23 in a cloud session, on master `2e53f0f` (rebased on `ea04983`, R3's close-out). The user approved "electrical parts" as the next step toward the CNC router (project thread "Next step to the router"): limit switches, a power supply, a spindle controller, rated terminals, connectors and wire gauges, end-to-end current checks, a power budget that sizes the supply, and a check that each switch sits at the end of its axis's travel, all as general aicad features. Technical decisions are delegated to the controller (CLAUDE.md, "How work runs"). Parallel rules (roadmap addendum, 2026-10-23): W3 takes OCCT-080 to 089; spec §10, the roadmap, CLAUDE.md's Done/Next lines and project memory change only in the merge, after a rebase on `master`; R3's close-out docs (PR #7) may land first. Standing rules from the user: a model/measurement mismatch is always reported, never fitted or carved out; a render of the router at the milestone's close, showing how close it is and what is missing.

It rests on:
- **The W3 baseline probe** (`docs/superpowers/practice/electrical-probe-baseline/`, on master `2e53f0f`): a fresh Sonnet agent asked to finish the router's electrics (switches on each axis, a supply, the spindle's controller, the supply sized, every cable rated end to end). Its report and metrics are added when it ends; §11 takes its stuck points.
- **Two research reports, written for W3:** `docs/superpowers/research/reports/Limit switches and homing.md` and `Power and wiring ratings.md`, with their notes in `research_notes/Electrical parts/`. Every catalogue value below comes from them, with its source.
- **The carry-overs that name it:**
  - W1: "limit switches, and a check that each trips at its stroke end (all three cable runs: FINDINGS, capability 8)"; "an electrical catalogue: controllers with connector ports (Decision 18), power supplies, the spindle's volts and amps"; "cable ampacity".
  - The catalogue's own `NOT_YET` (`catalog/kinds.py`): "limit switches, endstops and sensors".
  - The roadmap's capability map: "Electrical envelopes: controller boards (hole pattern), PSU, fans, glands, IEC inlet, microswitches".
  - The router's own docstring: "the spindle's 10.4A on unrated ferrules (not checked)".

## Changes from the plan

The plan (`docs/superpowers/plans/2026-10-23-aicad-w3-electrics.md`, "Decisions made while planning") measured the code and changed the sketch below in these places; the plan's text wins where the two differ:
- **The budget** is +8s on the Mac or +10% of master back to back on the same machine: the cloud box builds the router in about 200s, where +8s is inside run-to-run noise (plan Decision 30).
- **Conductors under 0.75mm²** take VDE 0298-4 group 2 (it matches CF5 exactly) rather than "not rated"; IEC 60204-1's B2 is quoted as a second figure (conduit, not a chain). Grouping is 0.8 for two loaded cables in a chain, applied and labelled unsourced for three or more (Decisions 6, 7).
- **`Power`** lives in `aicad.core.power`; `Power.into(share=)` carries the driver's 0.67; `Power.signal` gains `form`, `supply`, `residual` and `shared` (Decisions 2 to 4).
- **`LimitSwitch` is an assembly** of a case and an actuator (a part is one connected solid, and `turns` pairs parts); `turns` learns a pressed pair through `RigidSweep.pressed`, passing only where a sibling `trips` names the switch (Decisions 19, 23).
- **Circuits are pure** (`aicad.parts.circuits`). A socket port takes several cables and is never a junction; `Cable(terminals=)` names what each end is crimped with at a socket. One circuit per cable: the per-core split is a carry-over (Decisions 8 to 11).
- **A device's own terminal block** takes the maker's port rating when the block itself is unrated (Mean Well's barrier strip, the DM556's blocks) (Decision 14).
- **Signal circuits** carry 5mA (5V over grbl's least pull-up, 1kΩ), are checked for fit, and are not counted by `rated` (Decision 13).
- **Volt drop** is an info line with no threshold: the 3% figure is not in the research (Decision 16).
- **`trips` speed and acceleration** are given where no `drives` on the slide sits in the same `checks()` (the router's stages hold theirs) (Decision 23).
- **The router** states `margin=0.1` (Jameco's lower bound) for the spindle governor's 5.0A of 6A (83%), with its reason; its three junctions move from JST_XH to JST_VH, since XH doesn't take a 0.5mm² core (Decision 29, Task 6). LRS-50-24 and LRS-50-12 rows join for the board and the plotter.
- **The spindle's speed signal:** if the DLC32's spindle output is PWM only against the governor's 0-10V input, the router models the converter it needs as a part of its own (labelled) and the record reports the mismatch; the user leaves such choices to the example (Decision 10 below).

## Why

**The router moves, checks and has a fab pack, and it could not be switched on.** Its electrical side stops at its cables:
- **It can't home.** No catalogue part is a limit switch, so no axis knows where it is. `aicad catalog "limit switch"` answers "not yet" with a template for a part of your own, and nothing checks that a switch of your own trips where it should.
- **Its loads have no source.** Three NEMA 23s at 2.8A and a 500W spindle hang off a 100 x 75mm controller board. The board (the MKS DLC32) takes 12 to 24V; the docstring's "48V drivers" are nowhere in the model; there is no supply, no stepper driver and no spindle controller, so the BOM can't buy them and nothing says the supply is big enough.
- **Its currents are checked at one link in four.** `cables_ok`'s `current` rule knows a motor's winding current and a cable's `current=`. It reads each end's crimp housing (`JST_XH`, 3A) and passes a terminal with no rating as "not checked": the spindle's 10.4A goes through `FERRULE_15` into a screw terminal nobody rated. The conductor itself is never rated: a 0.14mm² core would carry the spindle's 10.4A without a word. Nothing on the far side of a terminal (the socket it plugs into) carries a rating at all.

So a builder ordering from the fab pack would get no switches, no supply, no drivers, and wiring whose ratings were never read.

## Principles

1. **Ratings are the maker's, each with its source; an unrated link is named, never passed silently.** Every amp, volt, watt and millimetre of travel comes from a datasheet (or is labelled typical or assumed, as W1's rows are). A link with no rating is reported "not checked" with what to fit instead, and `electrics_ok` counts those links, so "every link rated" is a pass condition a machine can be held to (§5).
2. **Electrical facts sit on ports.** A part's electrical side is a property of the port a cable ends at: a supply's output, a driver's motor terminals, a switch's contacts, a board's limit input. Cables already join ports; W3 gives the ports volts, amps and roles, and every check reads the circuit the cables make.
3. **One current, found once, read by every link.** The current through a cable comes from the loads beyond it on its circuit (a motor's winding, a spindle's power at its volts, a board's draw), found by walking the circuit from its source. The conductor, each terminal and each socket are all held to that one figure.
4. **Geometry decides a switch, not a declaration.** Where a switch trips is measured: the striking face's distance from the switch's actuator along the slide, at the travel's end. A switch placed 3mm too far fails at its pose, with the shim or the move that fixes it.
5. **General, not router-shaped.** Nothing in W3 knows about routers. A printer's endstops, a lift's supply and a robot arm's drivers use the same parts and checks.

## What is there

- **Cables** (`parts/cable_data.py`, `parts/cables.py`, `kernel/cable_checks.py`): `CableSpec` (od, cores, `mm2`, bend factors, life), `Terminal` (allowance, `rating` amps per contact, `pins`, `per_core`), `Cable(spec, ends=, via=, current=)`. A port two cables share is a junction. `cable_current(node, cable)` takes `current=`, then the largest `current=` of any cable joined through junctions, then the winding current of a `Nema` at an end. The `current` rule reads each end's terminal; `resistance` gives the loop's ohms over the cut (IEC 60228 class 5, three sizes).
- **Ports** (`core/part.py:64`): `name`, `ref`, `hardware`, `load`. A cable's end is a port; its `hardware` is a `Terminal` on the cable's side. Nothing describes the device's side.
- **Units** (`core/units.py`): `W` (power, R1) and `A` (current, W1). No volts, no temperature.
- **Bought parts:** `Nema` (a `lead` port; `torque.current`, `resistance`, `inductance`), `Spindle` (a `lead` port; `power_in`, `power_out`, no volts), `Board` (four boards' outlines and holes; no electrical ports). `drives(..., supply=48)` reads a pull-out curve by supply volts, a plain number.
- **Slides** (`kits/mech/slide.py`): `mech.Slide(part, along, range, at=, carried=, rides=, chains=)`; `slide.to(p)`; `turns` proves the range free of collisions and says nothing past its ends.
- **The fab pack** (`kernel/fab_bom.py`): every `process = "none"` part with a spec is a bought row; cables come by the metre from `cables_ok`'s records, terminals and ferrules in the to-buy block, the harness as WireViz YAML (`kernel/cable_export.py`).
- **The router** (`examples/router`): seven cables, all ending at the tray's four ferrule ports (`lib/router_parts.py:254`) beside an MKS DLC32 on a printed tray.

## 1. Electrical parts in the catalogue (`aicad.parts`)

A new pure data module, `parts/elec_data.py`, holds five kinds, each a `_BoughtIn` with sourced values in W1's style (a value of your own labelled given, every field checked at your line, a refusal naming the field):

| Kind (`aicad catalog ...`) | Spec | What a row carries | Rows (from the research) |
|---|---|---|---|
| `limit_switch` (aliases: endstop, microswitch, limit switch, proximity sensor, homing sensor) | `SwitchSpec` | `family` (`lever`, `roller`, `plunger`, `inductive`); the body (l x w x h) and its mounting holes (d, positions, screw); a mechanical switch's actuator positions along its stroke from the mounting datum: free (`fp`), operating (`op`), release (`rp` = op + md), total travel (`tt`), and operating force; an inductive sensor's thread, length, rated distance `sn`, assured distance (`sa`, 0.81·sn unless published), a correction factor by target material, hysteresis and repeat accuracy; the contact's rating (A at V) and life; its output (`no`, `nc`, `npn_no`, ...) and supply window | Omron SS-5GL, SS-5GL13, SS-5GL2; D2F, D2F-L, D2F-L3 (roller); V-15, V-155, V-156 and V-153 -1C25; D2HW (plunger and long hinge lever); E2E-X4MD1 (M8 inductive, 2-wire); LJ12A3-4-Z/BX (M12 inductive, a reseller's figures with IEC 60947-5-2's bounds, labelled); EE-SX670 (slot) and TCST2103. The KW12-3 hobby switch is left out: no travel figures are published (the research) |
| `power_supply` (psu, power supply, smps) | `SupplySpec` | output volts, amps and watts; the derating by ambient (°C, fraction) pairs; efficiency; the input window; outline and mounting holes (thread, positions, face); the output and input terminal blocks as `Socket`s | Mean Well LRS-350-24, LRS-350-48, LRS-600-24, LRS-600-48, RSP-500-48 (constant-current overload: Mean Well's choice for motor loads), SE-600-48. Each with its overload mode and peak (the LRS-350's 150% for 1s), inrush and input current. The derating curves are graphics: read off the plotted curve to the grid, labelled "read by eye" as R1's pull-out curves are |
| `stepper_driver` (driver, stepper driver) | `DriverSpec` | input window (V), the phase current range (A, peak and RMS), its supply draw rule (§3.3), outline and holes, its power and motor terminals as `Socket`s, its control input (step, dir, enable) | Leadshine DM556 (its input window conflicts, 20-45V in its table and 20-50V in its text: the table's, the lower, is kept), DM542; StepperOnline DM556T. Supply draw: Gecko's ≤ 0.67 of phase current, Leadshine's 50 to 70% (§3.3) |
| `speed_controller` (spindle controller, pwm controller, governor) | `ControllerSpec` | input window, its rated output current, the input it takes (PWM, 0-10V, knob), outline and holes, its sockets | the 500W kit's governor (0-100V DC, 6A, a 0-10V input; a reseller's), and the generic 10-50V PWM board (40A rated by one seller, 60A by another: the lower kept; a knob only, no external input). Both unbranded, labelled |
| `socket` (terminal block, screw terminal, header) | `Socket` | the device's side of a connection: its `rating` (A per contact, at a stated volts), the conductors it takes (`wire`: mm² range, and the `Terminal`s that mate with it: ferrules up to a size, a housing's own header), pitch and pole count | a 5.08mm PCB screw terminal, a 3.5mm one, Mean Well's barrier strip, Phoenix PT 2,5 and UT 2,5, Wago 221, the JST XH, PH and VH headers, Micro-Fit and Mini-Fit Jr. headers |

The existing rows gain what the research publishes:
- **`CableSpec.amps`:** each core's current rating at 30°C from the maker's own table (igus prints one per datasheet: 10A at 0.5mm² to 21A at 1.5mm², and the families differ: CF5 12A and CF130.UL 14A at 0.75mm²), derated by ambient (IEC 60204-1's factors) and by loaded cores (VDE 0298-4 Table 26). A row whose maker gives none takes IEC 60204-1's column for its section, labelled; below 0.75mm² (no IEC figure) it is "not rated" (§4).
- **`Terminal.wire`:** the conductor section a terminal takes (a ferrule's mm², a crimp contact's AWG range as mm²). `FERRULE_05` on a 1.5mm² core is refused by `cables_ok` (§4), naming `FERRULE_15`.
- **Ferrules have no rating of their own:** Phoenix's AI datasheet, now opened, gives none, and its terminal blocks are rated at a stated section. So `FERRULE_*` stays `rating=None`, and `current` reads the socket it goes into instead of reporting it "not checked" (Decision 3). `PHOENIX_AI`'s note ("not opened") is corrected.
- **Two W1 rows disagree with their own pages now,** and are reported, not quietly changed: `GX16_TYPICAL`'s Olimex page now says 20A where the row took 5A (the row keeps the sellers' 4 to 7A spread and adds the page's figure to its note: the lower stays), and `OZ_LEAD`'s URL is gone (the row keeps its archived figure, its note saying so).
- **`ToolSpec.volts`:** a DC spindle's winding volts, so its current is `power_in / volts`, derived, and `Cable(current=10.4*A)` on the router goes away. The research found the DC52 row's 48V in doubt: the common 500W ER11 kit is a 100V motor on a 0-100V, 6A governor (two resellers), a 48V winding appears only in listing titles, and a 100V motor on 48V tops out near half speed (a forum report, 5000 of 12000rpm). The row states its winding with both sources, and the router takes the 100V kit (§8). An AC spindle (a VFD row) is "not checked" until W3 has a VFD (§9).
- **`BoardSpec` electrical ports** for the four boards where their makers publish them: the supply input (window), the limit inputs (count, logic level, the header), the stepper outputs or driver sockets, the spindle output. A port no maker places is placed by assumption and labelled, as the tray's terminals are today (Decision 18 of W1).
- **Units:** `V` (volts: W/A, so `48*V * 10*A` is 480W) joins `W` and `A` in `aicad`. Temperatures stay plain °C numbers (`ambient=40`), as `drives(supply=48)` takes volts today; `drives` also takes `supply=48*V`.

`catalog/kinds.py` drops the limit switch from `NOT_YET` and gains a `KIND_QUERIES` entry per new kind.

## 2. Electrical ports (`power=`)

A port takes `power=`, its electrical role, read by every W3 check:

```python
self.port("dc_out", self.terminals_frame, hardware=MW_BARRIER, power=Power.out(48*V, 7.3*A))
self.port("dc_in", self.in_frame, hardware=SCREW_508, power=Power.into((24*V, 50*V), feeds=["motor"]))
self.port("motor", self.motor_frame, hardware=SCREW_508, power=Power.out(None, 4.2*A, set_by="motor"))
self.port("x_limit", self.xlim_frame, hardware=JST_XH_HEADER, power=Power.signal("in", volts=3.3*V))
self.port("contacts", self.pins_frame, hardware=QC_187, power=Power.signal("out", rating=(5*A, 30*V)))
```

- **`Power.out(volts, amps)`:** a source. A supply's output, a driver's motor terminals (`set_by="motor"`: its current is the motor's winding current, within the driver's range), a controller's spindle output.
- **`Power.into(volts, *, amps=None, watts=None, feeds=(), efficiency=None)`:** a load or a pass-through. `volts` is the window it takes (one value or a (low, high) pair). It draws `amps`, or `watts / volts`, plus what its `feeds` (its own `out` ports) draw, through its `efficiency` (the maker's, or the research's typical figure, labelled).
- **`Power.signal(direction, *, volts=None, rating=None)`:** a switch's contacts or a sensor's output (`"out"`), a board's input (`"in"`). It carries no budget, only a level and a rating.

The catalogue's parts declare theirs from their specs: `PowerSupply`, `StepperDriver`, `SpeedController` and `LimitSwitch` (new parts, §3), `Board` (its spec's ports), `Nema` (its `lead` is `Power.into` at its winding current: the driver sets it), `Spindle` (its `lead` is `Power.into(volts, watts=power_in)` where its spec gives volts). A part of your own gives `power=` on its own ports.

**Circuits.** Cables join ports; junctions join cables. A circuit is a connected set of ports and cables with exactly one `out` or a signal `out` and its `in`s. `aicad.kernel.circuits` (new) builds them once per build from the cables below the checking assembly, and finds:
- each circuit's source, its volts, and its loads;
- each cable's current: the sum of the loads beyond it from the source (a tree; a loop in a circuit is refused, naming the two cables that close it);
- a supply's total draw: its circuits' loads, a pass-through's (a driver, a controller) its own draw plus its outputs' over its efficiency, recursively.

A cable whose ends carry no `power=` stays a W1 cable: its current is `current=` or the motor rule, as today.

## 3. The new parts

All are bought parts (`process = "none"`) with W1/W2's port habits: `mount` (the hole pattern, `reach`able, with its screw as hardware), named electrical ports at their terminals (each with its `Socket` as hardware and its `power=`), and a body that is the maker's outline.

### 3.1 `LimitSwitch(name)`

Origin at the mounting face, its holes through the body, +z out of the face it mounts by. Ports: `mount`, `actuator` (a frame at the actuator's tip at its free position, n along its stroke, out of the switch), `contacts` (`Power.signal("out")`). The body is drawn as two solids: the case, and the actuator at its free position (the lever's swept envelope from free to total travel for a lever, a cylinder for a plunger, the sensing face for an inductive sensor). The actuator solid is named, so `turns` and `trips` can tell it from the case (§5).

### 3.2 `PowerSupply(name)`, `StepperDriver(name)`, `SpeedController(name)`

Each its maker's outline and holes. A supply's `dc_out` and `ac_in`, a driver's `dc_in`, `motor` and `control`, a controller's `dc_in`, `spindle` and `control`. Where a maker gives one output terminal pair for several wires (a Mean Well's three V+ screws), the port's `Socket` says how many conductors it takes.

### 3.3 What a driver draws

A chopper driver draws from its supply what its motor dissipates and delivers, not its phase current. Gecko puts the supply current at most at 0.67 of the phase current, and Leadshine at 50 to 70% for an unregulated supply (`Power and wiring ratings.md`, "Stepper drivers"). W3 takes Gecko's ceiling, the high end of both: a driver's `dc_in` draws 0.67 × its motor's set current at the supply's volts, labelled with Gecko's source. It already is the all-axes-moving case, so no diversity factor goes on top. Leadshine's advice that a regulated supply be oversized beyond that is quoted in the record as the stricter reading.

## 4. `cables_ok`'s current, end to end

The `current` rule reads every link a cable's current passes, each at the cable's current from §2:
1. **The conductor:** `CableSpec.amps` × `grouped` where the cable rides a chain with others (the research's grouping factor), against the current. Over it fails, naming the catalogue cable that carries it (the smallest od that does). A cable with no rating is "not rated".
2. **Each end's terminal:** a crimp housing's contact rating (`Terminal.rating`), derated by its pin count where the maker gives a table (Micro-Fit, Mini-Fit Jr.). A ferrule passes to its socket.
3. **Each end's socket:** the port's `hardware` when it is a `Socket` (the device's side), its rating, and whether it takes the terminal and the conductor (`Socket.wire`, `Socket.takes`): a 1.5mm² ferrule in a 5.08mm block rated to 2.5mm² fits, a 2.5mm² one in a JST header doesn't.
4. **The terminal fits its conductor:** `Terminal.wire` holds the cable's core section (a ferrule's size).

The rule's record lists every link with its rating and source, and the links it could not rate. `allow("cable-current", reason=)` stays for a known over-current. `resistance` takes IEC 60228's other class 5 sizes the research gives, and adds the loop's volt drop at the cable's current against 3% of its circuit's volts (the research's figure for machine wiring; IEC 60204-1 13.5's 5% for the machine's whole run) as an info.

## 5. `electrics_ok(machine, *, ambient=40, margin=None)`

One declaration in the machine's `checks()`, yielding one record per rule, as `cables_ok` does:
- **`supply`** (per supply): its circuits' total draw, all loads at once (no diversity: the research's sources disagree, and the conservative figure is the honest one), against its rating derated at `ambient` (its curve), with `margin` headroom: default 20%, the top of Jameco's "at least 10% to 20%"; Mean Well's own FAQ asks for 70% load (30%), which the record quotes as the stricter reading and `margin=0.3` adopts. Over fails, naming the catalogue supply that carries it, or a second supply.
- **`volts`** (per load): its circuit's volts inside its `Power.into` window. A 48V supply on the DLC32's 12 to 24V input fails, naming a 24V supply or a buck converter of your own.
- **`fed`** (per load): every `Power.into` port has a source. A motor's lead that reaches only a board's signal pins, or a spindle with no controller, fails.
- **`wired`** (per switch): every `LimitSwitch` (and every `Power.signal("out")`) reaches an input, and the input fits it (the research's board fit): the header's supply against a powered sensor's window (the DLC32's 5V pin can't run a 6-36V LJ12A3), a 2-wire sensor's residual voltage against the input's pull-up (the E2E-X4MD1's 3V against the DLC32's 3.3V), and no input taking two signals unless its spec says it may (two NC switches in series on one pin is a fact the declaration states). NC wiring is the research's advice (grbl's wiki: a broken NC wire is caught); a NO switch on a hard limit warns `limit-no`.
- **`rated`**: the count of links (conductor, terminal, socket) across the machine with no published rating. Each is listed. `electrics_ok(..., rated="all")` fails while any remains, for a design meant to be held to "every link rated"; the default lists them and passes.

Each record names its source and its fix, as every W1 rule does. The machine's `ambient` is its enclosure's air (40°C default: the research's figure for an unvented electronics box, or the supply's own rated ambient, whichever is lower).

## 6. `mech.trips(switch, slide, end, *, striker=None, speed=None, accel=None, pull_off=1*mm, seek_only=False)`

The research (`Limit switches and homing.md`, "The check: four inequalities per switch") sets the check. Take `s` the slide's position, positive toward `end` (`"low"` or `"high"`), `s_end` the travel's end there, `s_hs` the hard stop, `s_op` where the switch operates once mounted, `t` its trip tolerance and `d = v² / (2a)` the stopping distance at the fastest speed that can reach it. Then:

1. **No false trip inside the travel:** `s_op − t ≥ s_end`.
2. **Trips in time:** `s_op + t + d ≤ s_hs`: the axis stops before its hard stop.
3. **Not over-driven:** from the trip to the stop, the actuator is pressed at most 0.9 of its least overtravel (Omron's 90%). Head-on this is `s_hs − (s_op − t) ≤ 0.9·OT`; a dog that slides past a roller lever holds it on its flat, so the flat must run at least `t + d` past the trip; a proximity or slot sensor has no overtravel, only a gap: the target passes within its assured distance (`0.81·sn` × the target's material factor: aluminium 0.4 from both ifm and Pepperl+Fuchs) and never touches its face.
4. **The pull-off clears the release band:** `pull_off > md` (a lever's movement differential; a sensor's hysteresis, ≤ 0.2·sn by IEC 60947-5-2 where the seller publishes none). grbl's and FluidNC's 1.0mm default fails an Omron V-156 (md 1.5mm), so the check says which `$27` to set.

Each is measured, not declared:
- **`s_op`:** a ray from the actuator's tip along its stroke (reversed) is cast against the `striker` (default: the slide's part and `carried`) at poses past `s_end`, giving the actuator's depression at each pose. The switch operates where the depression reaches its `op`. A ray that never meets the striker fails "not struck", naming how far off the ray the striker's nearest face lies. Sampling the depression, rather than assuming a face square to the stroke, covers a head-on lever, a sliding dog and a slanted face alike.
- **`s_hs`:** the first pose past `s_end` where the slide's moving parts touch a still part other than the switch's actuator (the case counts), found by `turns`' own sweep, searched to the trip plus `d` plus 10mm. None found within that: the axis has room, and the record says so.
- **`t`:** the switch's operating tolerance (the row's ±) plus its mount's: Omron's ±0.4mm general tolerance for holes on a printed host, the hole-position tolerance of the host's process for a machined one (the shop default F1 states), or `LimitSwitch(..., adjusted=True)` for a slotted mount set at assembly, where `t` is the switch's own ± alone and the build gets a `step_note` to set it.
- **`v`, `a`:** `speed=` and `accel=`, or the `drives` declared on the same slide (its `speed` and `accel`): the axis's rapid. `seek_only=True` reads the homing seek instead (grbl's 500mm/min default, or `speed=`), for a machine whose soft limits keep rapids off the switch; the record says that the design depends on soft limits being on.

The research's arithmetic for the router: at X and Y rapid (100mm/s at 1000mm/s², `d` = 5.0mm) every head-on lever in the catalogue fails rule 2 or 3 (SS-5GL's OT is 1.0mm, D2F-L's 0.55mm, D2HW's long hinge 2.5mm). So a head-on lever is a homing switch at seek speed behind soft limits, and a hard limit at rapid needs a dog with at least 5mm of flat or a proximity sensor. `trips` tells a designer which, at their own numbers.

The record gives the trip position on the slide's scale, the pull-off, the stopping room left, the depression at the stop, and each figure's source. `turns` reads a `LimitSwitch`'s actuator solid against the strikers `trips` names as touching by design (its case stays checked): `trips` owns the contact. A switch carried by the slide and tripped by a still dog is the same check with the roles swapped.

## 7. Outputs

- **The fab pack's BOM** buys the new parts as bought rows (the spec's name, its maker in its source) with no new code beyond each spec's designation, and the sockets come with their devices (`supplied_with`).
- **The cut list and harness** (`aicad export --format cables`): every new cable, each connector's pins from its socket's pole count, the supply and its loads as WireViz connectors with their ports' names.
- **`aicad export --format fab`'s `GAPS.md`** lists every link `electrics_ok` couldn't rate.
- **A power table** (`<root>.power.tsv` in the cables export, and in the fab pack): each supply, each load with its volts, amps and source, the total, the derated rating and the margin.

## 8. Showcase: the router, switched on

`examples/router` gains an electronics bay on the base beside the tray and three switches:
- **Power:** by the research's arithmetic one 48V rail can't carry it: three steppers at Gecko's ceiling are about 270W and the spindle 500W, 770W, past any 600W supply at 20% headroom. So the spindle gets its own supply (its kit's governor, below), the drivers an LRS-350-48 (270W of 350, 77%: inside 20% headroom, outside Mean Well's 70%, and the record says both), and the DLC32 a 24V rail. `electrics_ok` holds each.
- **The spindle's volts:** the catalogue carries both windings with their sources (`DC52_500W` at 100V, the kit most sellers ship; `DC52_500W_48V` from the listing titles). The router takes the 100V kit (the controller's choice; the user leaves part choices to the example, Decision 10): its own 0-100V governor is the speed controller, 5A at 500W, its 0-10V input driven from the board's spindle output, and its speed figures stay at 12000rpm.
- **Drivers:** three DM556-class drivers; each motor's chain cable now ends at its driver's `motor` terminals instead of the tray. The board's step and direction signals reach the drivers on signal cables.
- **The spindle:** its cable ends at the speed controller; the controller's PWM input at the board's spindle output.
- **Switches:** one per axis at the end each axis homes to (the DLC32's X−, Y− and Z− inputs: one input per axis), on brackets of the router's own, each `mech.trips(...)` at the axis's rapid (no `seek_only`), each wired NC to its limit input through a clip-held cable. By the research's arithmetic a head-on lever can't stop X's or Y's 5.0mm rapid, so they take an Omron roller lever struck by a dog with a flat on the moving plate (or an inductive sensor, if the bay's 24V feeds it); Z's 0.4mm may take a long hinge lever on machined holes. `trips` decides, and the Outcome records what the first attempt failed.
- **Every link rated:** `electrics_ok(self, rated="all")` passes, so no "not checked" is left on the router.
- **Pins** in `tests/test_router.py`: the supply's draw and margin, each switch's trip position and stopping room, the new cut lengths.

The plotter (`examples/plotter`) gains a supply for its EiBotBoard and its servo, so a second machine with a board-integrated driver runs `electrics_ok`.

A render of the router (both ends of travel, the electronics bay in view) goes to the user at the close, with the list of what the router still lacks (Decision 9).

## 9. Out of scope

- **Mains wiring and electrical safety:** the IEC inlet, fuse, switch, earth bonding, creepage and clearance, an enclosure's IP rating. The supply's AC input is a port with no cable, named "not checked: mains" in `electrics_ok`'s record. The roadmap's design report keeps "electrical safety" in its honest limits.
- **VFD spindles and AC motors,** closed-loop steppers' encoders, servo drives.
- **Signal integrity:** shielding, noise, pull-ups, debounce. The research's NC-wiring advice goes in the help as advice.
- **Thermal modelling of the enclosure:** `ambient` is given; nothing computes it from the bay's heat.
- **Fuses and breakers** as a check (the research's sizing rule goes in the help as advice), and short-circuit current.
- **Firmware settings** beyond `pull_off` and the seek speed: no Grbl `$` file.

## 10. Success criteria

1. **Units:**
   - each catalogue row's values match its source (the research tables), each with its source;
   - `Power`'s refusals name their fields; a circuit with two sources or a loop is refused naming the cables;
   - the circuit walk gives each cable's current on fixtures: a star, a daisy chain, a pass-through, a junction;
   - `current`'s four links on fixtures, each failing alone, each naming its fix;
   - `electrics_ok`'s five rules each fail alone on a fixture and pass on its fix;
   - `trips`'s five conditions each fail alone on a fixture (struck off-ray, trips inside the travel, pull-off under md, hard stop before the trip plus the stopping distance, crushed past tt) and pass on its fix, and the inductive case.
2. **Properties (Hypothesis, `ci` and `fuzz` profiles):**
   - a load added to a circuit never lowers a cable's current or a supply's draw;
   - raising the current never turns a failing link into a passing one;
   - the derated rating is monotone in `ambient`;
   - `trips`: moving the switch away from the striker along the stroke moves the trip position by the same amount, and the pass region in its offset is one interval.
3. **Real models:** the router and the plotter build clean with `electrics_ok`, and the router's every link is rated (`rated="all"`).
4. **Speed:** the router's cold build grows by at most 8s against master, back to back (`electrics_ok` and three `trips`; the new cables' `cables_ok` rules).
5. **Discovery:** `aicad catalog "limit switch"`, `psu`, `driver`, `speed controller` and `terminal block` find their kinds; `aicad help electrics` and `docs/guide/electrics.md` cover the model; `aicad help --find homing` and `--find "power budget"` lead to it; every refusal names its fix.
6. **The after-probe:** a fresh agent with the baseline's brief unchanged, on the W3 branch: every number it reports is aicad's; fewer tool calls than the baseline; fewer stuck points, none of them the baseline's electrical ones.

## 11. The baseline's stuck points

The baseline (Sonnet, on master `2e53f0f`) placed a supply, a speed controller and a roller-lever switch per axis with a dog on each plate, wrote its own `psu_margin` check, and recorded 13 stuck points. Each maps to a section:

| # | Stuck point | W3 |
|---|---|---|
| 1 | No datasheets reachable (the proxy refused meanwell.com): every supply, controller and switch figure assumed | §1: sourced rows |
| 2 | No conductor ampacity: `current=` read against the end terminals only | §4 link 1 |
| 3 | No volt drop; no resistance for 0.14mm² | §4 (`resistance`, more IEC sizes, the drop) |
| 4 | No supply budget: a hand `psu_margin` over numbers it supplied, the drivers' 2.33A its own estimate | §5 `supply`, §3.3 |
| 5 | No supply, switch or controller parts: modelled by hand with made-up materials | §1, §3 |
| 6 | `Terminal` mixes a ferrule and a block: no separate ratings | §1 `Socket`, Decision 3 |
| 7 | `Cable(current=)` has no per-core split | §2: each circuit's current is per cable; a cable carrying several circuits (motor phases, a switch pair) is one current per core group: the plan decides whether W3 needs it or it is a carry-over |
| 8 | A motor's or spindle's lead port takes no terminal hardware, so its end couldn't be rated | §2: the lead's `power=`; the lead's far end carries the terminal |
| 9 | No motor current reachable in the model | §2: `Nema`'s lead is `Power.into` at its winding current |
| 10 | `turns(allow=)` takes a cutter tip only: the switch went into `Slide(rides=)`, hiding its case | §6: `turns` leaves the actuator to `trips`, the case stays checked |
| 11 | No hard-stop sweep: distances measured by hand at poses | §6: `s_hs` found by the sweep |
| 12 | A part must be one connected solid: the lever overlapped its case | §3.1: the switch draws its actuator as its own named solid |
| 13 | `cnc-small-hole` on the M2 switch taps needed an allow | §8: the router's switch mounts; a lint fix is out of scope |

Its own design choices agree with the research: it chose a roller lever and a dog, not a head-on lever, and widened the base for the bay (needing a fifth foot). It ran 132 tool calls in 1h29m for $11.82 API-equivalent (`metrics.md`; the wall time includes two of its builds the controller killed by mistake). Its last full build passed 457 checks, with every electrical figure assumed or its own.

## Decisions

1. **Facts on ports, not a separate schematic.** A netlist beside the geometry would say the same things twice and drift. Cables already join ports, so a port's `power=` makes the circuit the cables draw. A schematic export (WireViz already) reads it.
2. **All loads at once.** The budget sums every load at its rating. A diversity factor would need a duty cycle nobody declares; the research's sources disagree on one. The margin (given or default) is where a designer takes credit, labelled.
3. **Ferrules inherit their socket's rating.** The maker says so; reporting a ferrule "not checked" forever would keep the router's spindle unrated whatever its block.
4. **The hard stop is found, not declared.** `trips` sweeps past the range end for the first touch, as `turns` sweeps within it; a declared stop could be wrong, and the geometry has the answer.
5. **`turns` leaves a switch's actuator to `trips`.** A homing switch's lever is pressed at the travel's end by design (Grbl's machine zero sits inside the switch's release band). Reading that as a collision would make every homed axis fail `turns`. The case stays checked, so a striker that hits the switch's body still fails.
6. **`V` is a unit; °C is a number.** Volts multiply with amps into watts and are checked in `Power`. A temperature in aicad is only ever an ambient read against a derating table, so a plain number keeps it simple, as `supply=48` did.
7. **W3, not "E2".** Electrics extend W1 and W2's cables, and the roadmap's E1 is frame strength.
8. **OCCT IDs 080 to 089** (the parallel rule's next block).
9. **A render at the close** (the user's standing rule, 2026-10-23): both ends of travel, the switches and the bay in view, with what the router still lacks.
10. **The example picks its own parts.** The user (2026-10-23): aicad is a generic system and you model what you need with it. So the catalogue carries every sourced variant with its source, and the router's part choices are the controller's, recorded here and in the Outcome.

## Outcome

W3 was built in a cloud thread from master `ea04983` (R3's close-out, PR #7), on branch `claude/project-thread-ysdlkx`. The branch is 45 commits with this close-out: 204 files, +27,833/−720 against master (`src`: 65 files, +8,525/−366). The maker PDFs the cloud box could not reach (its network denies meanwell.com, leadshine.com, omc-stepperonline.com and the distributors) were read on the user's server and committed as `research_notes/Electrical parts/datasheets.md` (fix batch 3).

**How it ran.**
- Plan Tasks 1 to 12 were each built by a subagent and reviewed by a fresh one. Every review asked for changes. There were 17 fix batches, each re-reviewed (alone, in pairs, or folded into the next task's review), then the final whole-branch review, its fix batch (16), a re-review, and fix batch 17. The polish loop was capped there; fix batch 17 was not re-reviewed.
- Fix batches 5, 7 and 9 and Task 8 ran in worktrees beside the next task, and were cherry-picked in.
- Two Criticals were found:
  - Task 2: the W1 pin's 0.34mm² resistance.
  - Task 11: `adjusted=True` on all three router switches, whose mounts were round holes and a round post hole, so nothing could be set at assembly. Y's 0.1mm of room and Z's 3.4 of 3.65mm rested on the declaration. Fix batch 14 added slotted clearance holes (`hole.clearance(..., slot=, along=)`), and `trips` now reads `adjusted=True` from the mount's slots or fails "set at assembly".
- The Importants that changed the model most:
  - Task 5: the circuit cache went stale across a pass-through, and an unknown load drew 0A (fix 6).
  - Task 6: fits were skipped when no current was known, and a DC pair's conductor count was wrong at a socket (fix 7).
  - Task 7: an unread derating curve and an uncounted load passed `rated="all"`, and `rated` classified links by their text (fix 8: structured `Link` fields).
  - Task 8: `turns` exempted a switch's actuator against every mover, and the mount tolerance was read along the stroke only (fix 9). Fix 9's re-review found a sub-1mm rib on the contact line false-failing (fix 10).
  - Task 9: socket poles were the maximum, not the sum; feeds landed on the same pins; the power table was written without `electrics_ok`; a 0A load passed (fix 11).
  - Task 10: the guide and help were stale against fix 8; a rating not its maker's became a gap at every link (fix 12).
  - Task 11: the documented moved pose failed: `trips` took the cutter, 1mm into the spoilboard at `z_pos=-40mm`, for X's and Y's hard stop (fix 13: the hard stop is a contact the seek runs into, past `turns`' allowances). Also the maker-thread path in `hole_checks` called an assumed depth "the maker's" (fix 14).
  - Task 12 and fixes 13 and 14: the EiBotBoard's catalogue ports contradicted the board file the task had read; `drives` read the 2A winding where the board sets 1.25A; `trips` skipped a contact present at the travel's end for the whole sweep (fix 15).
  - **The final review** (five Important, fix 16): one build carried three figures for one motor current; `drives` read the set current only over a direct cable; every load's draw was labelled "typical", so `rated` could not see an assumed draw; the library `Servo` carried the plotter's pen-lift reasoning and never read `stall_amps`; `cables_ok` and `electrics_ok` each took their own `ambient`.
  - **Fix 16's re-review** (one Important, fix 17): Geckodrive's 0.67 share counted as the maker's figure on Leadshine's and StepperOnline's drivers, hiding the router's three driver draws from `rated`.

**What shipped** (§1 to §8):
- **Units and power:** `V` joins `W` and `A`; `drives` takes `supply=48*V`. `Power.out`, `Power.into` and `Power.signal` (`aicad.core.power`) on `port(power=)`, each refusal naming its field. `Power.into` takes `share=` per feed (a driver's 0.67, a linear regulator's 1.0) or `efficiency=` (both refused), `peak=` (reported, never counted), and `basis=` (maker, standard, typical or assumed; none is "declared"). A `set_by="motor"` source holds its load at the port's top, keeping the winding's figure as `asked`.
- **The catalogue** (`parts/elec_data.py`), every value with its source: 18 switch rows (Omron levers, rollers and plungers, the D2HW, two inductive sensors and two slot sensors), 8 supplies (the six Mean Well rows of §1 plus LRS-50-24 and LRS-50-12, with their derating curves, outlines and base holes read from the PDFs), 3 drivers (DM556, DM556T, DM542T), 2 speed controllers (the 500W kit's governor, the 10-50V PWM board), the device-side `Socket` rows, `CableSpec.amps` from igus' tables with IEC 60204-1 and VDE 0298-4 derating, `Terminal.wire`, and `ToolSpec.volts` (`DC52_500W` at 100V and `DC52_500W_48V`, both sourced). Board ports for the DLC32 and the EiBotBoard (the latter from SparkFun's v2.3 board file). The limit switch leaves `NOT_YET`; the KW12-3 stays there (no travel figures published).
- **Parts:** `LimitSwitch` (an assembly of a case and a named actuator), `PowerSupply`, `StepperDriver`, `SpeedController`, each with its maker's outline, holes and powered ports; `Nema`, `Spindle`, `Servo` and `Board` declare theirs.
- **Circuits** (`aicad.parts.circuits`, pure): one walk per build from each source through junctions and pass-throughs. Two sources or a loop are refused naming the ports or cables. A socket port takes several cables and is never a junction; `Cable(terminals=)` names the crimp at a socket. Signal circuits carry grbl's 5mA.
- **Cable ratings at every link:** `cables_ok`'s `current` reads the conductor (its amps × grouping, at the ambient), each end's terminal, each end's socket, and the terminal's fit to the core, each with its source and its fix. Ferrules take their socket's rating (Decision 3). `resistance` gives the loop's drop as an info line, with no threshold.
- **`electrics_ok(machine, *, ambient=40, margin=None, rated="list")`:** `supply` (all loads at once against the derated curve, Jameco's 20% by default, Mean Well's 70% quoted), `volts`, `fed`, `wired` (header supply against a sensor's window, a 2-wire residual, a PWM output on an analog input, shared inputs; `limit-no` and `driver-current` warnings), and `rated` (every link, unread curve and draw whose figure is not its maker's or a standard's, listed; `rated="all"` fails while any remains). `rated` fails when a sibling `cables_ok` reads another ambient.
- **Trips and slotted holes:** `mech.trips(switch, slide, end, ...)` holds the research's four rules (no false trip, in time, not crushed, pull-off over md), each measured: the actuator's depression along its contact line, the hard stop by a sweep (a contact already present at the end is swept for deepening, and fails "carried contact" where no `turns` judges it), and the mount's tolerance by its host or its slots. `turns` leaves a pressed pair to the `trips` that names it, and keeps the case checked. `hole.clearance(slot=, along=)` is read by `screw_fits`, `reach`, the connections graph, the hole tables and `build_order`.
- **Outputs:** the BOM buys the new parts with their rows' sources, and a bought part of your own states its own (`Part.bought_source`, with `not_checked` for GAPS.md). The harness takes a socket's poles; `<root>.power.tsv` in the cables export and the fab pack; GAPS.md lists unrated links, unread curves and fits, assumed draws, mains inputs and `seek_only` switches; the build order gives each adjusted or seek-only switch its setting note (grbl `$20`, `$22`, `$25`, `$130` to `$132`). `build_order` drives each screw with the key the model's own `reach` names.
- **Discovery:** `aicad help electrics`, `docs/guide/electrics.md` (three built examples), MCP (`aicad://reference/electrics`), the five catalogue kinds, `--find homing` and `--find "power budget"`, the skills, main spec §4.2's new codes.
- **The router:** an electronics bay inside the base's footprint (no fifth foot): three DM556T drivers on an LRS-350-48 (5.63A of 7.3A, 77%), the spindle on its kit's KIT_GOVERNOR_500W (5A of 6A, 83%: `margin=0.1`, Jameco's lower bound, stated), the board and a PWM-to-0-10V converter (tinycontrol's LC-LM358-PWM2V, the router's own part: the DLC32's spindle output is PWM, the governor's input 0-10V) on an LRS-50-24. Thirteen new cables (20 in all) on seventeen clips; three switches, all `adjusted=True` on slots: X and Y a D2HW_ROLLER on a dog, Z a D2HW_LONG_HINGE head-on. 647 checks (332 before), 52.5kg (49.5kg), the back middle foot moved from x 0 to 160 (feet[1] read 13.4kg at the moved pose). The spindle's 10.4A `current=` is gone: the walk gives 5A, the governor's 100V into 500W.
  - **First failures, per switch** (the docstring records them): the DM556 failed `volts` on every driver at 48V (its window tops at 45V), so the row is the DM556T. Not adjusted, at the rapid, X failed no false trip, in time and not crushed (pressed 2.7mm); Y no false trip and in time; Z not crushed (4.4 of 3.65mm). Adjusted, Z passes at its rapid; X and Y still fail in time (5mm of stopping distance against 1.6mm and 0.1mm to their hard stops: X's nut on its BF10, Y's carriage on its motor plate).
- **The turns speed pass** (the user chose a time-boxed pass over accepting +53%): `turns` reuses what a pose gives a cable (its solve, its pipe, its box distances) and the moves a sweep reads, instead of recomputing them per pair. Results are identical (the router's 647 checks and 102 diagnostics diffed before and after), and `tests/mech/test_fuzz_w3_turns_caches.py` checks the cached readings against fresh ones. `turns` on the router went from 114s to 51s (criterion 4).
- **The plotter:** an LRS-50-12 in a bracket of its own feeds the EiBotBoard. The supply gives 1.93A of 4.2A (46%: 0.67 × 2 × 1.25A + 0.25A), and the SG90's 0.65A stall is reported as a peak over the LM317M's 0.5A, not counted. `drives` reads the motors at the board's 1.25A (X ×7.0, Y ×6.5). The leads pass at 1.25A with no allow. 260 checks.

**The after-probe** (`docs/superpowers/practice/electrical-probe-after/`, a fresh Sonnet agent with the baseline's brief, which differs only in its SHA line and work folder, and the baseline's starting project, on `db76df8`, before fix batches 16 and 17). No `COMPARISON.md` was written; the figures are from each run's `metrics.md` and `REPORT.md`.

| | Baseline (master `2e53f0f`) | After (W3 `db76df8`) |
|---|---|---|
| Tool calls | 132 | 170 |
| Wall time | 1h29m (two builds lost to the controller) | 3h08m (the model 2h22m) |
| Builds | 26, 20 failed | 42, 20 failed |
| Cost, API-equivalent | $11.82 | $17.22 |
| Last full build | 457 checks | 560 checks |
| Stuck points | 13 | 11 |

- **What it could now do and check:** it placed catalogue parts for everything (three D2HW_ROLLERs, an LRS-600-48, an LRS-350-48, an LRS-50-24, the PWM_10_50V_40A controller, three DM556Ts, the DC52_500W_48V), each in the BOM. aicad checked `trips` on all three axes (`seek_only`: 1mm past the travel's end, 0.97mm before X's and Y's hard stops), `electrics_ok` at 40°C and its own 15% margin (the spindle supply 10.4A of 12.5A, 83%; the drivers' 5.63A of 7.3A, 77%; the board's 1A of 2.2A), and every cable's links (the spindle's CF10_4G15C rated 14.6A at 40°C carrying 10.42A, ferrule fits into each socket). The fab pack wrote `power.tsv`. The baseline wrote its own `psu_margin`, assumed every rating, and measured dog-to-stop distances by hand.
- **Its own figures, labelled as such:** the 15% margin, a 40A terminal on the PWM board, 48V out of the PWM board, the board's 1A draw. The JST_XH to VH change at the junctions was a failure the baseline's model had and `cables_ok` now reads.
- **Its stuck points:** none of the baseline's 1 to 4, 7 to 9 or 11 to 13. Two touch the baseline's 6 and 10 in a narrower form. None was fixed before the close:
  1. A terminal rating with a source has no documented place (the PWM board's block, the DM556T's `BLOCK_508_DEVICE`, the board's `dc_in`): carry-over.
  2. A speed controller's output volts can't follow its input: carry-over.
  3. A `turn` failure names a distance, not a neighbour order that works: carry-over.
  4. Mean Well's 3mm base threads through a 12mm plate: the failure doesn't offer a counterbore or spacer: carry-over.
  5. The root's `turns` doesn't read stage-level `trips`, so they were declared twice; `turns(allow=)` takes cutters only: carry-over.
  6. `Clip(on=)` takes a direct child only: carry-over (W2).
  7. The `contacts` port's direction is fixed: carry-over.
  8. A clip's sense along `along=` can't be stated: carry-over (W2).
  9. A head-on lever can't stop at rapid, so `seek_only`: `trips`' own answer, as on the router.
  10. Mains, fuses, e-stop, EMC between the spindle and limit cables, enclosure heat: out of scope (§9).
  11. series 08's separator thickness is unpublished: a catalogue gap.
- It missed two lookups: a grep for `LimitSwitch` (no hits in what it searched) and `help SpindleSpec` (no topic). Its cold build of its copy took about 7 min; `turns` once took 268s alone.

**§10, one by one:**
1. **Units:** met (`tests/test_w3_*.py`, 20 files; the final review's light set, 875 passed).
2. **Properties:** met by 13 `test_fuzz_w3_*` files with `ci` and `fuzz` profiles: load monotonicity, a failing link stays failing, derating monotone in ambient, the trip's offset and its one-interval pass region, plus the set current, slots, harness and the build order's tool; a fourteenth, `tests/mech/test_fuzz_w3_turns_caches.py`, holds the turns speed pass's cached readings to fresh ones.
3. **Real models:** the router and the plotter build with `electrics_ok`. **`rated="all"` is not met on the router.** It states `rated="list"` (a recorded decision, against §8 and §10), and its `rated` record lists nineteen gaps, none fitted away:
   - the three stock motor leads' gauge (assumed);
   - the three DM556T DC blocks (no block rating published);
   - the governor's spindle terminal, and the board's and the converter's input terminals (no drawing names them);
   - the governor's derating (no supply row to read);
   - the board's and the converter's draws (unpublished);
   - the three motors' 2.8A windings and the spindle's 500W (typical rows);
   - the three drivers' 0.67 shares (Geckodrive's rule on StepperOnline's driver).

   **X and Y `trips` are `seek_only=True`,** against §8's "no `seek_only`" (a recorded decision): no switch or bracket stops 100mm/s at 1000mm/s² inside 1.6mm and 0.1mm of the hard stops, and moving the stops costs travel. The design depends on grbl's soft limits and a homing seek at 500mm/min or less; the build order and GAPS.md say so.
4. **Speed:** met after the turns speed pass. Decision 30's budget is +8s on the Mac or +10% back to back here. Task 11 measured +52.6% on the cloud box (master 237.6s, W3 362.7s), most of it in `turns` (+108s: X's sweep pairs 875 to 1924, `z_limit` re-solved at every step, the X × Y cable cells 87 to 544), and theaiserver confirmed it before the pass (179.7s, +53.5%; `turns` 114s). After the pass (`2d8985a`), on theaiserver (48 cores, idle, Python 3.13, fresh caches, alternating runs): master `ea04983` 116.59s and 116.07s (median 116.3s), the branch 116.96s and 117.14s (median 117.1s): **+0.6% against +10%**. The slowest checks: master `turns` 60s, `tip_ok` 32s, `reach` 13s (332 checks); the branch `turns` 51s, `tip_ok` 32s, `reach` 14s (647 checks). Peak RSS: master 1,209,756 kB, the branch (`585b075`) 1,223,664 kB (+1.1%). The router's docstring and `docs/guide/examples.md` now state the measured 117s.
5. **Discovery:** met (`tests/test_w3_discovery.py`).
6. **The after-probe:** fewer stuck points (11 against 13), none of them the baseline's electrical ones but in narrower form (above): met. Fewer tool calls: **not met** (170 against 132). Every figure it reported came from aicad apart from the four it labelled its own.

**Departures from the plan:**
- The stock motor leads did not gain an `mm2` (the drawings give no AWG): their rating rests on an assumed gauge, which `rated` lists.
- Several signal outputs may share one input, as one signal circuit (`Circuit.sources`) (Task 5).
- The plan's "four 3A loads on an LRS-350-24 pass" contradicts the 20% margin (12A of 14.6A is 82%): the test passes them on the LRS-600-24 and holds the LRS-350-24 to fail at the default and pass at `margin=0.1` (Task 7).
- `trips` samples the depression every 0.5mm, not 0.25mm (Task 8).
- The router's drivers are DM556T, not DM556 (the DM556's 45V top). The converter is a part of the router's own, as §8's contingency allowed.
- Task 11 changed the library: `LimitSwitch` exports its case, `hole_checks` takes a bought part's sourced thread depth as the least engagement (warning `short-engagement`), and `build_order` uses `reach`'s key.
- Additions the reviews asked for, beyond the spec: slotted clearance holes, `Part.bought_source` and `not_checked`, `Power(basis=)`, `Power.into(peak=)`, a share per feed, and `trips`' "carried contact".
- The after-probe ran on `db76df8`, before fix batches 16 and 17.

**The suite:** on theaiserver at `2d8985a`, 14,125 passed, 1 failed, 2 errors and 9 skipped in 86m41s. The three were R2's and R3's tip tests, whose `ZStage` subclass overrode `extras()` and so lost the W3 switch; `7eed80c` gives the switch and the tool their own hooks (`switch_extras`, `tool_extras`), and those files rerun green (43 passed). The long fuzz run (`--hypothesis-profile=fuzz`, `tests/test_fuzz_w3_*.py`): 41 passed in 3m35s.

**OCCT:** none. No misbehaviour was met or worked around, so none of W3's 080 to 089 was used, as R3 used none of 070 to 079. The next free ID stays OCCT-070 (`occt-issues.md` ends at 069).

**Carry-overs:**
1. **No way to declare a driver's set current.** A `set_by="motor"` port's amps is its range's top (the DM556T's 5.6A, the EiBotBoard's trimpot at 1.25A), so a DIP switch set to 2.0A on a 2.8A winding can't be stated. The messages say "at most".
2. **Per-core-group current:** one circuit per cable (Decision 11, the baseline's stuck point 7).
3. **A grouping factor for three or more loaded cables** in one chain: 0.8 is applied and labelled unsourced (Decision 7).
4. **A volt-drop threshold** with a read source (Decision 16).
5. **Ambient agreement only within one `checks()`:** a `cables_ok` in a sub-assembly's own `checks()` at another ambient is not compared.
6. **Peaks are not passed up through pass-throughs:** a servo's stall is reported at its own rail only.
7. **One word, two meanings:** a `Power` with no basis reads "declared" in its source text, where the links' provenance reads "datasheet" for a maker's or a standard's rating.
8. **A sensor's slotted adjustment:** its nuts and its bracket's hole are not modelled, so a sensor shows no screw and fails `adjusted=True`.
9. **The present-contact sweep** samples at 0.5mm and judges a deepening by boolean common volume: a step under 0.5mm can be missed, and tessellation can give a false stop on a skid (the safe side).
10. **The SG90's figures** (4.8 to 6V, 0.25A, 0.65A) are resellers', recalled, not read (the TowerPro host refused).
11. **The EiBotBoard's motor headers** are taken as plugged from the top; the board file places them mirrored.
12. **Mains, fuses, the e-stop, EMC and enclosure heat** are not modelled (§9; the after-probe's point 10).
13. **A bought part's BOM row groups by name,** ignoring `bought_source`.
14. **`turns`' speed:** the budget is met (criterion 4), but `turns` is still the router's slowest check (51s of 117s): the swept pairs and cable cells the bay added remain.
15. **From the after-probe:** a socket rating with a source; a speed controller's output following its input; the root's `turns` reading stage-level `trips` (and `turns(allow=)` for a named pair); `Clip(on=)` on a grandchild; a `contacts` port's direction; a clip's sense; a `turn` fix naming an order; a counterbore or spacer offered for a short maker thread; a chain with published separators.
16. **From the plan, still open:** board ports for the SKR and the Uno; Mini-Fit Jr.'s derating by circuit count; a two-motor gantry's squaring switches; the clearance round a flush inductive face; the spindle's start current; a dog's ramp angle against speed; `cnc-small-hole` on M2 taps.
17. **Data still unread:** the terminal blocks' wire ranges and torques; a ferrule's minimum section; the DM542T's source (a maker host); the LRS-50, RSP-500 and SE-600 strips carried as the 9-pole `MW_BARRIER`; a head-on sensor's earliest operate (taken at sa less 0.1·sn, where a unit may operate out to 1.1·sr).
18. **Smaller ones:** the converter's VHB pad, its PWM input's volts window and its 1 to 3kHz against the firmware's PWM; the `inductive sensor` and `optical endstop` asks rank lever rows first; fix 7's ferrule swaps moved those ends' allowance from 15 to 11mm, unrecorded in its commit.
