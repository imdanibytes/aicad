# aicad W5: wiring to the pin (design)

Date: 2026-10-28. Daniel's question (thread "Wire the router to the pin, then design boards"): the router's electrics
are "wires", and you can't plug a bunch of wires together and have it go. He chose "A then B": first the machine's
wiring to the pin (this spec), then designed boards (schematics to stripboard, shield and PCB layouts, a spec of its
own after this one lands).

## What is there

- W1 to W4: a `Cable` joins two ports; `Power` on a port says what it gives, takes or signals; the circuit walk
  (`aicad.parts.circuits`) finds each cable's current; `cables_ok` rates every link (conductor, terminal, socket);
  `electrics_ok` holds supplies, volts, feeds, signal fits, earthing and the e-stop; the fab pack writes
  `power.tsv`, GAPS.md and a WireViz harness (`aicad export --format cables`); controller settings write grbl `$`
  settings and FluidNC's `axes:`.
- What is not there: **a port is one point.** The DM556T's control port is one `Power.signal("in", form="logic")`,
  the DLC32's `x_step` one `Power.signal("out", volts=5*V)`, though the first is six terminals (PUL+, PUL-, DIR+,
  DIR-, ENA+, ENA-) and the second four (E, S, D, G). So:
  - nothing says which core lands on which terminal; the harness draws each cable "straight through", wire i to pin
    i, and where two cables share a socket's poles it says "which share a pole is yours" and does not draw it;
  - nothing checks polarity, a winding split across two phases, an output on an output, a single-ended signal with
    no return, or that a 3-core cable can't carry a four-pin interface;
  - FluidNC's pins are written `NO_PIN` ("the board's own, not modelled");
  - there is no diagram a builder can wire from.

## Principles

- **Facts sit on ports, as before.** Pins are a port's (`port(..., pins=)`), declared once on the catalogue part,
  each with its source. A port with `power=` but no `pins=` gets pins derived from its `Power`, labelled assumed, and
  `rated` lists it.
- **Default by role, override by name.** aicad lands a cable's cores by matching its ends' pins by role (plus to
  plus, a step output to a step input). An agent writes `wiring=` only where the match is ambiguous or the builder's
  choice. Every landing says whether it was matched or declared.
- **Pure Python.** Pins, the pairing, the nets and the checks never import OCP or `aicad.kernel`. No new geometry:
  the cable bodies are unchanged.
- **Refusals name the fix**, at the user's line (`bad-pin`, `bad-wiring`).

## 1. Pins (`aicad.core.pins`)

`Pin(name, role, *, net=None, level=None, firmware=None, source=None, open_ok=False)`, a port's terminal in the order the part
prints them (pin 1 first). `name` is what is printed on the part (`"PUL+"`, `"+V"`, `"13"`), `role` one of:

| role | what it is | examples |
|---|---|---|
| `"+"`, `"-"` | a DC rail's positive and its return (0V, GND) | a supply's V+/V-, a driver's +V/GND, a header's 5V/GND |
| `"L"`, `"N"`, `"PE"` | mains line, neutral, protective earth | an inlet, a supply's AC strip, a contactor's 1/L1 |
| `"coil"` | a motor winding's end, `net` its phase end (`"A+"`, `"A-"`, `"B+"`, `"B-"`) | a stepper's lead, a driver's motor block |
| `"out"`, `"in"` | a single-ended signal, `net` the signal (`"step"`, `"dir"`, `"enable"`, `"pwm"`, `"limit"`, `"speed"`), referenced to its part's `-` | the DLC32's S and D, its limit header's IO |
| `"in+"`, `"in-"` | an isolated (opto) input's anode and cathode, `net` the signal | the DM556T's PUL+/PUL- |
| `"com"`, `"no"`, `"nc"` | a switch contact | a D2HW's C, NO, NC; a button's 11 and 12 |
| `"unused"` | a terminal nothing may land on | |

- `level`: an output's high volts, an input's accepted window `(low, high)`, an opto input's
  `(volts, (i_min, i_max))` or `(volts, (i_min, i_max), i_typ)`, its volts a rated high or a high window `(low,
  high)` (the DM556T's 4 to 5V, 7 to 16mA, typical 10mA: "4-5V when PUL-HIGH", "logic signal current 7 10 16 mA",
  "add a resistor ... 2k for +24V"; fix batch 3), kept as an `OptoLevel`, a 2-tuple `(high, (i_min, i_max))` with
  its `low` and `typical`.
- `firmware`: the controller's own name for the pin (`"gpio.32"`, `"i2so.1"`), read by the FluidNC writer.
- A port's `pins` must agree with its `Power` (a `Power.into` DC port has a `+` and a `-`; a `Power.signal("in")`
  has an `in` or an `in+`/`in-` pair; a socket's `poles` at least the pins): `bad-pin` naming the field.
- **Internal commons.** All `-` pins of one part are one node inside it (a board's ground plane), unless its port is
  `isolated=True` (a Mean Well output isolated from its AC side, an opto input) or `common=False` (fix batch 3: a
  low-side switched output, whose M- is the switching MOSFET's drain, not its 0V: the speed controllers' spindle
  terminals, their `-` pin's source "low-side switched: M- is not GND"). `PE` pins of one part are one node (its
  chassis).
- **Derived pins.** A port with `power=` and no `pins=` gets pins from its Power (DC: `+`, `-`; a contact: `com`,
  `no` or `nc` by the switch's `wiring`; a logic input: `in`, `-`), each named by its role and labelled assumed.
  A derived signal pin has no net: it matches any single signal pin of the other direction at the far end. A pole
  (`passes=`, or `Power.into(None, feeds=)`) is one conductor: `L` or `N` when mains, one `+` or `-` when DC.
- **Needed pins** (`needed`, `wired_pins`): what a cable must land. Never an `unused` pin; never an `open_ok=True` pin
  (the part works with it unconnected, as its `source` says: the DM556T's ENA+/ENA-, "By default it is left
  UNCONNECTED (ENABLED)"; fix batch 2: data, not a rule on the net's name); a contact's `com` and the contact its
  `wiring` selects (the other optional); not a rail a signal port offers (`offered`: a header's 5V, a board output
  header's 12/24V), though a fed sensor's `+` (a signal output with `supply=`) is needed; not an ac load's `N` (a
  carry-over: W4 models one line a circuit) or `PE` (held by `electrics_ok`'s `pe=` cores); everything else.
- **Forwarding.** A forwarded port keeps its child's pins and may not give its own (`bad-pin`); nets key nodes on
  `(port_origin(port), pin.name)`.

## 2. Cores on pins (`Cable(..., wiring=)`)

**Matched** (no `wiring=`): each pin at end a pairs with a pin at end b, in this order:

1. same role and net: `+`/`+`, `-`/`-`, `L`, `N`, `PE`, `coil A+`/`coil A+`;
2. a signal: `out` net X to `in` net X, or to `in+` net X; an `in-` takes the output part's `-` on the same port
   (an opto driven from a logic output, common cathode: the DM556T's PUL- on the DLC32's G);
3. a contact to an input: the switch's `com` to the input's `-` and its `nc` (or `no`, by `wiring`) to `in`.

A pair is optional when either pin is (the board's E on an `open_ok` ENA+), but a pin that needs a rail the other end
offers takes it (a sensor's + on a header's 5V). Needed pins left over at both ends, an opto's `in-` left over, or a
pin with two candidates make the match ambiguous: refused at the cable's line, naming the pins and a `wiring=` that
would land them (leftovers paired only by role). Needed pins left over at one end only are a fan-out (the router's
inlet L/N on a contactor's one pole): `open`, the node another cable's to land (Task 3's `landed` rule holds each node
over every cable at a port). The pairs take cores in a canonical order, the same whichever way the cable runs (a
signal by its output end's pin order, a common cathode after its last parent). A mains cord's core left over that is
its neutral (blue, beside an `L` landed) is "unmodelled" ("N: not modelled (W4's single-line mains: the neutral is a
carry-over)"), never a spare to cut back. The pairs take the cores in core order (a spec's `colors`
order where it has one; a stock lead's own `pins` fix its cores: LEAD_23HS22's BK is A+). Cores left over are
spares, cut back and insulated at both ends (said in `wiring.md`). W3's DC pair (Decision 7) stays: a 4-core cable
on a two-pin DC port lands one pair, the other two spare, unless `wiring=` doubles them.

**Declared**: `wiring={1: ("S", "PUL+"), 2: ("D", "DIR+"), 3: ("G", ("PUL-", "DIR-"))}`, keyed by core number or
colour (`"BK"`), each value `(pin at end a, pin at end b)` by name; a tuple lands one core on two pins at that end (a
bridge: a short link at that terminal, bought as a `Bridge` row: a twin ferrule or a link wire, whichever the socket
takes), `None` leaves that end unlanded (a spare's other end is never landed). Every core named, or `spare=` the rest.

**Junctions.** A port two cables meet at, at any of their ends, that has no pins of its own, no Power and no
`Socket` (a `Terminal` housing: the router's `x_join`) carries its terminal's pins (`pins=4` numbered 1 to 4): the
cable whose far end is pinned lands first, its cores on them, and the other cables take them, so a net runs through.
Any other port two cables share (a device port with pins and no socket) is a shared node: each cable is matched
against its real pins.

## 3. Nets (`aicad.parts.nets`)

One union-find per build over the nodes `(port, pin)`: joined by each landed core, each bridge, each junction pin,
and each part's internal commons. A net is named by its source's pin (`psu.dc_out.+V`, `board.x_step.S`). Kept on the
build as the circuit walk is, read by the checks and the outputs, never recomputed per rule.

## 4. `wiring_ok(machine)`

A declaration of its own (`yield from wiring_ok(self)`), one subject per cable or net, rules:

- `landed`: every core lands at both ends or is a spare; every pin a circuit needs has a core (a fed load's `+` and
  `-`, an opto's `in+` and `in-`, all four `coil`s, a switch's `com` and its wired contact); a pin with more cores
  than its socket takes (`Socket.per_pole`, or two in a twin ferrule where the socket's `ferrule_max` holds it) fails,
  naming a twin ferrule or a bigger block.
- `cores`: a cable has the cores its landing needs (the router's 3-core step cables on four-pin E S D G: fine
  matched to PUL+, DIR+ and a bridged PUL-/DIR-, ENA left open; a declared ENA fails "4 cores needed").
- `polarity`: no `+` on a `-` (one part's own + and - on one net: a short; a load's on its source's other rail:
  "reversed", a motor's "turns backwards"), `L` only on `L`, `N` only on `N`, `PE` only on `PE`, no two outputs on
  one net, no output on a `+` or `-`, no output of one named signal on an input of another ("step onto dir: swap
  cores 1 and 2"), no opto reversed (its `in+` on a `-`, its `in-` driven by an output unless its `in+` is on a `+`:
  "its LED never conducts"), no `in+` with no output (open) unless `open_ok`; each winding's two ends on one driver
  phase (A+ and B+ on one phase fails: "the motor will not turn"); a motor turned the other way (by parity: winding A
  reversed, B reversed, A and B swapped; two cancel) passes with a warning once a motor ("turns the other way: swap
  A+ and A- or invert the axis in firmware, `$3`").
- `levels`: each signal net, its output's form one its input takes (a PWM output on a 0-10V analog input fails,
  naming a converter, as `electrics_ok`'s wired rule reads the ports' `Power.form`), the output's level inside its
  input's window; at an opto input, the output at its rated volts passes, over it fails naming the series resistor
  its source gives for those volts (else `(V - V_rated) / i_typ`), under its high window fails (3.3V on the DM556T's
  4 to 5V), inside it its current is estimated from its typical current (`i_typ * (V - 1.2V) / (V_rated - 1.2V)`; its
  `i_max`, the best case, where no typical is published) and fails under `i_min`; where either side's figure is
  unpublished, the net goes on `rated`'s list, never passes silently.
- `reference`: a single-ended input shares a net with its output's `-` (a return core, or a common `-` through the
  supplies), else fails "no return: the signal floats". Opto inputs are exempt (their `in-` is the return).
- `firmware`: every controller pin a core lands on has a `firmware` name, else listed (the FluidNC file can't name
  it).

`electrics_ok`'s `rated` gains the derived pins and the unpublished levels. Each rule's record carries its pins and
cores so the outputs read it.

Task 3 (as built, `aicad.parts.wiring`, measured by `aicad.kernel.wiring`): the derived pins and unpublished levels
went on a `rated` rule of `wiring_ok`'s own (`wiring_ok(rated, <machine>)`, `rated="list"` or `"all"`), not on
`electrics_ok`'s: they are read from the landings and nets, which `electrics_ok` never reads (Decision 3), and with
them the opto currents only estimated (an output under the opto's rated volts: `i_typ * (V - 1.2V) / (V_rated -
1.2V)`, or `i_max`'s best case where no typical is published, fails under `i_min`; fix batch 3: under the opto's high
window fails outright), the twin ferrules on a socket giving no `ferrule_max` or wire range (fix batch 3) and the pins whose conductors could not be held to a socket (two or more
on a port with no `Socket`: the DM556T's P1, a bridged PUL-). Subjects: `landed` and `cores` per cable, `polarity`
per net of two or more pins, `levels` per net with an output and an input, `reference` per net with an output and an
`in`, `firmware` once where a core lands on a `Board`, `rated` once. `landed` reads each needed pin over every cable
at its port (`Landings.at`), says an uncovered mains `N` as W4's single line rather than failing it, leaves a short
pair's pins to `cores`, and holds each pin's conductors (a bridge's first pin holds the core and its link wire)
against `Socket.per_pole`, two fitting one twin ferrule where the socket takes ferrules and its `ferrule_max` and
`wire` hold both sections; a junction's pins are not counted (one core of each cable mates there). A winding is read
on the net of a motor lead's `X+`: on two driver phases fails, reversed warns `winding-reversed` (allowable). A
landing's refusal fails `landed` with `bad-wiring`; every other failure carries no code, as `electrics_ok`'s. Nets
are built once per run by `nets.nets_for(root)` from `landing.landings_for(root)` (`CheckRun.nets`; fix batch 3:
pure, so the declaration and the measures read one object; `kernel.measure` re-exports them).

## 5. Outputs

- **`wiring.md`** (fab pack and `--format cables`): per cable a table of core, colour, from (part, port, pin), to,
  terminal (ferrule, crimp, ring), and whether it was matched or declared; spares and bridges listed. Then **per part
  a terminal table**: each pin, what lands there and where it comes from (destination addressing, as a control panel
  is wired: `drv_x.control PUL+ ← core 1 BK of x_step, board.x_step S`).
- **The harness** (`<root>.harness.yml`): connectors with their pin labels, connections core by core to real pins;
  the "which share a pole is yours" case is drawn. Bridges are WireViz loops.
- **The wiring diagram** (`aicad drawing --wiring`, the fab pack's `drawings/wiring.svg` and `.pdf`): a block
  diagram in columns by circuit stage from the sources (mains, supplies, drivers and controller, loads and sensors),
  each part a box listing its ports and pins, each cable a line between ports labelled with its name and cores, each
  pin labelled with its destination. The drawing module's own SVG/PDF writer, no Graphviz.
- **FluidNC**: `fluidnc-axes.yaml` writes each axis's step, direction and disable pins and its limit pin (`:low` for
  an NC switch on a pull-up, `:pu` where the board has none) from the board's `firmware` names, and a `spindle` and
  `probe` block where they are wired; `NO_PIN` only where nothing is landed.
- **Commissioning** (the controller README): before power, a continuity check per net and a polarity check per
  supply output; the driver's switches (current, microsteps); the first power with the motors unplugged.

## 6. The catalogue

Pins with their sources on: `PowerSupply` (the LRS strip: L, N, FG, V- ×3, V+ ×3, MW_LRS_BLOCK), `StepperDriver`
(P1 PUL+ PUL- DIR+ DIR- ENA+ ENA-, P2 +V GND A+ A- B+ B-, the DM556T manual's §3.1 and §3.2 and its 5V, 7 to 16mA
window), `Board` (each `BoardPort`: the DLC32's limit headers 5V/GND/IO, its E S D G, its J7 and J18, from the pin
sheet and schematic, and their firmware names from FluidNC's DLC32 config; the EiBotBoard's), `LimitSwitch` (C, NO,
NC by family), `Nema` (its lead's A+ to B- by colour), `Spindle` (+, -), `SpeedController`, the mains parts (inlet
L N PE, the contactor's 1/L1 to 6/T3 and A1 A2, buttons' 11/12 and 13/14 by IEC 60947-5-1's numbering), the router's
converter. Cable specs gain their core colours where igus publishes them (else numbered, assumed).

## 7. The router

Every electrical part's ports get pins; its 20 cables and the mains box's wires land by matching, `wiring=` only where
needed. Expected: the step cables (CF9_3X014, 3 cores) land S→PUL+, D→DIR+, G→PUL-/DIR- bridged at the driver, ENA
open (the DM556T is enabled when ENA is unconnected); the limit cables land com→GND and nc→IO, the header's 5V spare;
the driver feeds a DC pair. `wiring_ok` passes; whatever it finds first is recorded in the router's docstring, as W3's
first failures were. The fab pack gains `wiring.md`, `drawings/wiring.svg` and a FluidNC file with no `NO_PIN` on a
wired pin.

## 8. Out of scope

Designed boards (milestone B), signal integrity (shielding, noise), SPICE or any simulation, wire-number sleeves'
printing, crimp tooling, PLC-style ladder diagrams, two-motor axes.

## 9. Success criteria

1. `wiring_ok` on the router passes with every core landed, and fails on seeded faults (a swapped phase, a reversed
   feed, a 3-core cable on a declared four-pin landing, a floating single-ended input), each naming the fix.
2. The plotter and the router build; every existing electrical test passes unchanged in meaning.
3. The fab pack's `wiring.md`, harness and wiring diagram agree core for core (one test reads all three).
4. FluidNC's file names a real pin for every landed controller pin.
5. Hypothesis fuzz tests (`ci` and `fuzz` profiles): matching is symmetric under swapping a cable's ends; every core
   lands on at most one pin set per end; nets are a partition; every terminal-table line has its cable-table line.
6. The router's cold build within 3% of master's.

## Decisions

1. Pins on ports, not on sockets: a socket is the hardware a port carries; its `poles` bound the pins.
2. Matching by role first, explicit `wiring=` second, as `via=` routes cables: aicad never guesses a landing it
   cannot justify; an ambiguous match is refused with the `wiring=` to write.
3. One new declaration (`wiring_ok`) rather than more `electrics_ok` rules: the pin rules read cables and terminals,
   not circuits, and a model with no `Power` can still be wired (W1's runs).
4. The wiring diagram uses destination addressing on block boxes, not a routed schematic: it lays out without a graph
   router and is how control panels are documented.
5. OCCT block 500-509 (pure Python: none expected).

## Outcome

W5 was built in a cloud thread from master `559678f`, on branch `claude/project-thread-vlu8l5`: 12 commits to the close-out (72 files, +10,605/−155), then master merged in. Each task was built by a subagent and reviewed by a fresh one; Tasks 4 and 6 ran in worktrees beside 2 and 3 and 5 and 7, and were cherry-picked in.

**How it ran.** Four fix batches, each folded into the next review:
- **Fix batch 1** (Task 1's review): DC poles (a fuse or relay contact has one pin), 0V input windows, pins refused on a forwarded port (one terminal, one pin set), derived signal pins unnamed, `needed()` (a header's 5V, the unwired contact, an ac load's N and PE are optional).
- **Fix batch 2** (Task 2's review, one Critical): a daisy chain through a pinned port was taken for a junction and landed its cores by number, polarity flipped silently; now only a pinless, powerless port is a junction. Junctions at either end, one-sided fan-outs `open` (not refused), the cords' blue core an unmodelled neutral (never "cut back"), `Pin(open_ok=)` from the DM556T's manual (ENA "left UNCONNECTED (ENABLED)"), a canonical core order.
- **Fix batch 3** (Task 3's review, one Critical): the kit governor's spindle `-` sat on the board's ground through the part's common (M- is the switching MOSFET's drain); `port(common=False)`. The review found the first `wiring_ok` too lenient: step onto dir, a reversed opto, PWM onto 0-10V and 3.3V into the DM556T all passed. Now each fails, with the opto's 4-5V high window and typical 10mA.
- **Fix batch 4** (the final review): the earth cores' far pins in the terminal tables, the one three-way test of criterion 3, the 23HS22 lead's colours (BK A+, GN A-, RD B+, BU B-: the STEPPERONLINE manual, via manuals.plus), link wires and Phoenix AI-TWIN twin ferrules bought, FluidNC's `stepping: engine: I2S_STATIC` and `dir_delay_us: 5`, the spindle's continuity check worded for its armature, the protective bonding test.

**What shipped** (§1 to §7): as specified, with these changes. Rail pins of one role on a port are one node (the LRS strip's three V+). `wiring_ok` keeps its own `rated` list (derived pins, unread levels, unread twin-ferrule fits), since `electrics_ok` reads no landings. Bridges are bought as link-wire and twin-ferrule rows in a "Wiring" BOM group rather than a `Bridge` part. FluidNC's limit modifiers follow FluidNC's own `Pin.h` (NC to GND on a pull-up is active high, no `:low`; NO is `:low`; `:pu` only without a board pull-up), and `shared_stepper_disable_pin` sits under `axes:` (`Axes.cpp`).

**The router:** every electrical part's ports carry sourced pins except the converter (this example's own part, derived, assumed). All 31 cables land by matching, no `wiring=`: the step cables S→PUL+, D→DIR+, G→PUL- with a link to DIR-, ENA open; limits COM→GND, NC→IO; feeds a DC pair; the stock leads by colour through the joins. 109 rules pass; `rated` lists 13 items. The fab pack gains `wiring.md`, `drawings/wiring.svg`, `-2`, `-3` and `.pdf` (three A3 sheets, 144 pin labels), the harness to the pin, FluidNC's pins (X I2SO.1/.2 gpio.36, Y I2SO.5/.6 gpio.35, Z I2SO.3/.4 gpio.34, the spindle's PWM on gpio.32) and a commissioning list. The plotter's servo pulse now lands (RB1 to the SG90's orange).

**Criteria.** 1, 3, 4, 5 met. 2: the router and plotter build and pass; the existing W1-W4 test changes assert real pins where they asserted straight-through, none loosened. 6: not measured on theaiserver (Daniel moved heavy runs to the cloud env); W5's added cost on a router check run, measured on the recorded router, is about 0.3s (landings 7ms, nets 2ms, 109 rules about 20ms, outputs up to 0.2s), about 0.2% of the 117s cold build. OCCT 500-509 unused.

**Carry-overs.**
- The neutral (W4's single-line mains): the cords' blue cores and the inlet's N are "not modelled".
- Designed boards: milestone B.
- A motor lead is a stepper's four coil ends (no brushed or three-phase motors); no differential output role; socket poles checked per port, not summed over ports sharing one block.
- igus CF9/CF10 core colours unpublished to the cloud env (cores numbered); the converter's pins and two levels unread; the LRS-50 strip's twin-ferrule fit unread.
- The diagram: a box taller than a sheet would overflow; crossings not minimised.
- FluidNC's DLC32 names come from a contributed config (typical), not cross-checked against the firmware's pin header.
