# Electrics: the machine's power and its switches

A machine's supplies, its drivers and controllers, the current through every cable and terminal, and a limit switch tripping at its axis's end: declared as ports with `power=`, checked by `cables_ok`, `electrics_ok` and `mech.trips_ok`, and bought through the fab pack's BOM; and which core lands on which terminal, a port's `pins=` held by `wiring_ok` (section 7). The full reference is `uv run aicad help electrics`, and `uv run aicad help switches` for the limit switches. [Back to the guide](README.md)

The parts are catalogue rows with their makers' figures, each sourced: `aicad catalog "limit switch"` (Omron's SS, D2F, V and D2HW, and two inductive sensors and two slot sensors), `psu` (Mean Well's LRS, RSP and SE), `driver` (Leadshine's DM556, StepperOnline's DM556T and DM542T), `"speed controller"` (the 500W spindle kit's governor, a generic PWM board) and `"terminal block"` (the sockets a cable's terminals go into). `PowerSupply("LRS-350-48")`, `StepperDriver("DM556T")`, `SpeedController("KIT_GOVERNOR_500W")` and `LimitSwitch("D2HW_ROLLER")` place them, each with its ports and their `power=`. Nothing else in aicad knows a part's class: a part of your own has the same checks if its ports say the same.

## 1. A port's `power=`

A port's electrical role is its `power=`, one of three forms, made by `Power.out`, `Power.into` and `Power.signal`. Volts are a unit, `V`: `48*V * 10*A` is 480W.

```python
"""A 24V supply and a fan, both of the model's own, to show power= on a port."""
from aicad import A, Assembly, Box, Datum, Part, Power, V, mm
from aicad.kits.wiring import KF301_508, Cable, cables_ok, electrics_ok


class Supply(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.out_frame = Datum.frame(at=(30 * mm, 0 * mm, 10 * mm), normal="+x")
        self.port("dc_out", self.out_frame, hardware=KF301_508,
                  power=Power.out(24 * V, 2 * A, source="the maker's sheet"))


class Fan(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 10 * mm)
        self.in_frame = Datum.frame(at=(-20 * mm, 0 * mm, 5 * mm), normal="-x")
        self.port("dc_in", self.in_frame, hardware=KF301_508, power=Power.into((12 * V, 28 * V), amps=0.4 * A))


class Cooling(Assembly):
    def build(self):
        self.supply = Supply()
        self.fan = Fan().at(200 * mm, 0 * mm, 0 * mm)
        self.feed = Cable("CF9_4X05", ends=(self.supply.dc_out, self.fan.dc_in))

    def checks(self):
        yield from cables_ok(self)
        yield from electrics_ok(self)

__main_part__ = Cooling
```

- **`Power.out(volts, amps)`** is a source: a supply's output, a driver's motor terminals (`Power.out(None, 5.6*A, set_by="motor")`: no rail volts, and the current is the motor's own, held within `amps`, the range's top: a motor wound for more runs at most at `amps` (the range's top, not a set current), and every check reads it there), a controller's spindle output. `peak=` is the maker's short-term figure above `amps`.
- **`Power.into(volts, ...)`** is a load or a pass-through. `volts` is one value, a `(low, high)` window, or `None` for a load whose volts its source sets. It draws `amps=`, else `watts=` over the circuit's volts, else, for a pass-through, `share=` of its `feeds`' currents (one figure, or one per feed: `share={"motor": 0.67, "servo": 1.0}`) or their watts over `efficiency=` times the volts, never both. `peak=` is a load's short-term draw over `amps` (a servo's stall): the `supply` record reports it and does not count it. `basis=` says where the draw comes from: `"maker"` (its maker's sheet), `"standard"`, `"typical"` (a public or common figure) or `"assumed"`; left out, it is your own ("declared"), and `rated` lists every draw that is not its maker's. A catalogue part's basis is its row's source's kind. `ac=True` is a mains input: it has no cable, and is recorded "not checked: mains".
- **`Power.signal("in" or "out", form=)`** is a switch's contacts or a board's input, carrying a level and a rating, no budget. `form` is one of `contact`, `npn`, `pnp`, `two_wire`, `logic`, `pwm`, `analog`; `volts=` an input's pull-up level; `rating=(5*A, 30*V)`, or every DC row as `ratings=((2*A, 12*V), (1*A, 24*V))`, a switch's contacts; `supply=` a powered sensor's window or a header's feed; `residual=` a 2-wire sensor's on-state volts; `shared=True` an input that may take two signals.
- **`source="text"`** says where the figures come from; the record quotes it.

A refusal is `bad-power`, at your line, naming the field and an example: a plain `48` for `48*V`, a window the wrong way round, `amps=` with `watts=`, `share=` with `efficiency=`, a share by feed that does not name each feed once, a share or efficiency outside (0, 1], a `peak=` under `amps=`, a basis not listed, a form or direction that is not listed, a rating that is not `(current, voltage)`. A `power=` that is not a `Power` is `bad-power` too; one on a part or a motion port (an export) is `bad-port`: give it on the child's own port.

## 2. Circuits

Cables join ports, and the cables make circuits: a circuit is one source (a `Power.out` port, or a signal output) and the loads it reaches. A port two cables share is a junction. A **socket** port (its `hardware` a `Socket`: a terminal block, a header) takes any number of cables and is never one; `Cable(..., terminals=("FERRULE_15", None))` names what each end is crimped with where it lands there (`None`: the socket's mate for a header, else the ferrule of the core's own section). A circuit with two sources or a loop is refused when a check reads it (`bad-cable`), naming the cables; several signal outputs on one input are one signal circuit (two NC switches in series: the input is `shared=True`).

A load draws, at the circuit's volts: its `amps=`; else `watts=` over the volts; else, for a pass-through, its `share` of its feeds' currents. A chopper stepper driver is the case: its `dc_in` is `Power.into((20*V, 50*V), feeds=("motor",), share=0.67)`, Gecko's ceiling of the motor's phase current (Leadshine says 50 to 70% for an unregulated supply), so a 2.8A motor on a DM556T draws 1.876A of the supply, not 2.8A. A linear regulator passes its load's current whole (share 1.0): the EiBotBoard's `dc_in` takes 0.67 of each motor output and 1.0 of its servo output. A motor on a driver that sets less than its winding (the EiBotBoard's 1.25A against a 17HS19's 2A) is carried at the driver's top: its cables, the supply's draw and `drives`' torque all read 1.25A, through any junctions between. A signal input draws its own `Power.signal("in", amps=)`; else its controller's pull-up, which the kit of the controller's firmware declares for its board (the board at the input, at its circuit's source, else the machine's; `aicad.kits.wiring.pull_ups.declare`: the cnc kit's grbl 5mA on the MKS DLC32, from grbl's wiki, 5V over its least pull-up, 1kΩ); else none, and its cables are fit-checked at no current. The core has no default. A load whose draw no maker publishes (the MKS DLC32 board's) is named and left out of the sum, and `rated` lists it: give `Power.into(..., amps=)`.

A cable's current is the sum of the loads beyond it from the source: a daisy chain carries more near the supply, a star each branch its own. A given `Cable(current=10.4*A)` wins, with the circuit's own figure stated beside it. A cable with no power anywhere is W1's: `current=` or the motor's winding at an end.

## 3. `cables_ok`'s current

`cables_ok(self, ambient=40)` holds the cable's current to every link it passes, each in the record with its rating and source. `ambient` is the room's temperature, a plain number in °C. A `thermal.network` in the same model takes over where it finds hotter: a supply is derated at the solved air round it (its enclosure's, if it is in one) and a cable at its own solved temperature. One machine has one air: where `electrics_ok` in the same `checks()` declares another `ambient`, its `rated` record fails naming both (give both `self.ambient`, as below).

```python
"""A driver bay: a 48V supply, a stepper driver and its motor, a 24V supply for the controller board, and a limit
switch wired to the board's X- input."""
from aicad import Assembly, deg, mm
from aicad.kits.cnc import MKS_DLC32, Board
from aicad.kits.devices import LimitSwitch, PowerSupply, StepperDriver
from aicad.kits.mech import Nema
from aicad.kits.wiring import Cable, cables_ok, electrics_ok


class Bay(Assembly):
    ambient = 40  # the bay's air in °C

    def build(self):
        self.psu = PowerSupply("LRS-350-48").at(670 * mm, 75 * mm, 0 * mm, -90 * deg)
        self.driver = StepperDriver("DM556T").at(500 * mm, 300 * mm, 0 * mm)
        self.motor = Nema(23, model="23HS22-2804S").at(540 * mm, 127.3 * mm, 55.5 * mm, 180 * deg)
        self.board = Board(spec=MKS_DLC32).at(250 * mm, -22 * mm, 0 * mm)
        self.psu24 = PowerSupply("LRS-50-24").at(354 * mm, -180 * mm, 0 * mm)
        self.switch = LimitSwitch("D2HW_ROLLER").at(180 * mm, 60 * mm, 0 * mm)
        self.feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.driver.dc_in))
        self.lead = Cable("CF9_4X05", ends=(self.motor.lead, self.driver.motor))
        self.feed24 = Cable("CF9_4X05", ends=(self.psu24.dc_out, self.board.dc_in))
        self.limit = Cable("CF9_3X014", ends=(self.switch.contacts, self.board.x_limit))

    def checks(self):
        yield from cables_ok(self, ambient=self.ambient)
        yield from electrics_ok(self, ambient=self.ambient)

__main_part__ = Bay
```

1. **The conductor.** The maker's own table when the row has one (`CableSpec.amps`: igus prints one per datasheet, 10A at 30°C for CF9's 0.5mm²), else VDE 0298-4 group 2 at 30°C by section (0.14mm² 2A, 0.25mm² 4.5A, 0.34mm² 6A, 0.5mm² 9A, 0.75mm² 12A, 1mm² 15A, 1.5mm² 18A, 2.5mm² 26A; a section between two rows takes the row below). That row, like a stock lead's assumed gauge, is not the cable's maker's, so `rated` lists the conductor (both LAPP rows are rated this way). It is derated by Kollmorgen's ambient factors (base 40°C: 30°C 1.15, 35°C 1.08, 40°C 1.00, 45°C 0.91, 50°C 0.82, 55°C 0.71, 60°C 0.58; nothing credited under 30°C, not rated past 60°C), by VDE 0298-4 Table 26's factor for the loaded cores (1 up to 4, then 0.75 at 5, 0.65 at 7, 0.55 at 10), and by 0.8 where another cable that carries current rides the same chain (Kollmorgen gives two cables in a duct; for more it is applied and labelled unsourced). Over it: `cable-current`, naming the smallest-od catalogue cable that carries the current.
2. **Each end's terminal.** A housing's rating per contact: JST's VH 7A and PH 2A and Molex's Mini-Fit Jr. 13A are their makers'; JST XH's 3A and Micro-Fit 3.0's 5A are distributors' tables and GX16's 5A sellers' listings, so `rated` lists those, as it does a conductor rated from VDE's table. A ferrule or a ring lug has no rating of its own (Phoenix's data gives none) and passes to the socket it goes into. The terminal must hold the core: `Terminal.wire` against the cable's section, so `FERRULE_05` on a 1.5mm² core is `cable-fit`, naming `FERRULE_15`.
3. **Each end's socket**, where the port's hardware is a `Socket`: its rating (a distributor's, like the KF301's 16A, is listed by `rated`); or, where the maker rates the device's port and not its block (Mean Well's barrier strip, a driver's motor terminals), the port's own `Power.out` amps (with no `source=` it is your declaration, and `rated` lists it); a device's block at a `Power.into` port (the DM556's `dc_in`) has neither, and is not rated; whether it takes the terminal and the section; and its poles against the loaded cores landing there (on a DC circuit a cable lands a pair, 2 of its loaded cores, the rest cut back).
4. **A junction's mate**, crimped with the same terminal: the other cable's core is stated.

**"Not rated"** is said and never passed: no table for the section (under 0.14mm², or a core section nobody published), an ambient past 60°C, a ferrule at a port that names no socket, a terminal or socket with no rating. A rating not read from its maker is no better: a conductor rated only from VDE 0298-4's table or an assumed gauge (LAPP's rows, a stock lead), a housing or socket rated from a distributor's table or sellers' listings, and your own with only `source=` text. `electrics_ok` counts all of these (`rated`, below), each with a fix its maker rates. A link over its rating passes with the warning `cable-current` (`self.allow("cable-current", on=self.lead, reason=...)` narrows it to one cable); one that does not fit (a terminal that does not hold its core, a socket that does not take the terminal or the section, more conductors than poles) fails with `cable-fit`, which cannot be allowed: a crimp that does not hold is not a judgement call. The fits are read whether or not a current is known, and a signal circuit (a limit switch's, at its input's pull-up) is fit-checked only. The `resistance` rule adds the loop's volt drop at that current as an info line with no threshold, none being sourced: `drop 0.034V at 1.876A, 0.07% of 48V`.

## 4. `electrics_ok`

`yield from electrics_ok(self, ambient=40, margin=None, rated="list")` in the machine's `checks()` yields one record per rule per subject. `ambient` is the bay's air in °C (40 for an unvented electronics box). A machine with no port carrying `power=` is refused, naming the parts that declare it.

- **`supply`**, per source: every load at once (no diversity: the research's sources disagree, and the conservative figure is the honest one) against the supply's rating derated at `ambient` by its curve (read by eye off the maker's graph, and labelled), with `margin` headroom. The default is 20%, the top of Jameco's "at least 10% to 20%"; `margin=0.3` is Mean Well's own advice of 70% load (FAQ Q30), `margin=0.1` Jameco's lower bound, and any fraction from 0 up to 0.9 is taken. Over it fails, naming the catalogue supply at the same volts that carries it, or a second supply. A supply of your own with only a `Power.out` is held to its stated amps, with no derating; `rated` lists it (no supply row), as it does a governor's output.
- **`volts`**, per load: its circuit's volts inside its window. A 48V supply on the DLC32's 12 to 24V input fails, naming a supply in the window or a buck converter of your own.
- **`fed`**, per load: a source reaches it. A motor lead that reaches only a board's signal pins, a spindle with no controller, a cable that reaches no source: all fail, naming the cable to add.
- **`wired`**, per switch, sensor output and driver output: it reaches an input, and the input fits it. A powered sensor's supply window is held against the header's feed (the LJ12A3's 6 to 36V against the DLC32's 5V pin), a 2-wire sensor's residual against half the input's pull-up (the E2E-X4MD1's 3V against 3.3V, assumed threshold), two signals on one input need `shared=True`, and a PWM output cannot sit on an analog input. A `LimitSwitch(wiring="no")` passes with the warning `limit-no` (grbl's wiki: use NC switches); a motor whose winding current is over its driver's range passes with the warning `driver-current` (the driver runs it at most at the top of its range, at less torque, and every check reads it there; the message names the winding it asks and a driver rated for it). Both are allowed with a reason.
- **`rated`**, once: the links on power circuits nobody rated (a conductor rated only from VDE 0298-4's table or an assumed gauge, and a housing or socket rated by anyone but its maker, included), each with its fix; each source whose derating was not read (a supply row with no curve, or no supply row at all: a supply of your own, a governor's output); each power load whose draw is not published; and each load counted at a draw not read from its maker (a typical or an assumed figure, a share of its feeds, your own bare `amps=`). It lists them and passes; `electrics_ok(self, rated="all")` fails while any remains, for a design meant to be held to every link rated. Both examples above pass as written and would fail under `rated="all"`: the Cooling's supply has no supply row and its KF301 blocks a distributor's rating; the Bay's board publishes no draw and its driver's `dc_in` block is not rated.

The supply's AC input is `Power.into(..., ac=True)`: recorded "not checked: mains" (mains wiring is out of scope).

`uv run aicad export parts/bay.py --format cables` writes `out/cables/bay.power.tsv`, read only from `electrics_ok`'s records: a block for each supply it checked, with its volts, rating, rating derated at that check's ambient, draw and margin (against the margin it was held to and Mean Well's 70%), then each load with its volts, amps, the rule that gave them and the source, and the total. A supply no `electrics_ok` checks is one line, never a block at an assumed ambient; a load with no published draw is "not counted", and its supply's margin then reads "draw unknown", never a pass. The margin and the ambient are read as the numbers the check held, never from its text. `--format fab` adds it to the pack; lists in `GAPS.md` everything `rated` counts (at the ambient on the `rated` record), each fit nobody read and each mains input; and gives each switch built `adjusted=True` its step in `build-order.md`: set it to trip that far past the travel's end, checked with a meter.

## 5. `mech.trips_ok`

`mech.trips_ok(switch, slide, end, homing=)` holds a limit switch (`homing` the controller's, a `cnc.Homing`: `cnc.GRBL` for grbl's defaults) to four rules at the slide's end (Limit switches and homing.md, "four inequalities per switch"), each measured, none declared. With `s` the slide's position toward `end` (`"low"` or `"high"`), `t` the trip tolerance and `d = v²/2a` the stopping distance at the fastest speed that can reach the switch:

```python
"""A carriage with a dog, a roller-lever switch over it: mech.trips_ok at the axis's rapid."""
import math

from aicad import M3, Assembly, Box, Datum, Extrude, Holes, Part, Sketch, hole, mm, s, xyz
from aicad.kits import cnc, mech
from aicad.kits.devices import LimitSwitch

RAMP, DOG_H, PRESS = 30.0, 5.0, 2.2  # the ramp's angle (deg), the dog's height over the carriage, the depression on its flat


class Block(Part):
    process = "cnc"
    material = "aluminium_6061"

    def __init__(self, x, y, z, **params):
        super().__init__(**params)
        self.size = (x, y, z)

    def build(self):
        self.body = Box(*(v * mm for v in self.size))


class Dog(Part):
    """A ramp rising DOG_H at RAMP degrees from its front (+x), then a flat to its back."""

    process = "cnc"
    material = "aluminium_6061"

    def __init__(self, flat=8, **params):
        super().__init__(**params)
        self.flat = flat

    def build(self):
        ramp = DOG_H / math.tan(math.radians(RAMP))
        self.body = Extrude(Sketch.polygon(points=[(0 * mm, 0 * mm), ((self.flat + ramp) * mm, 0 * mm),
                                                    (self.flat * mm, DOG_H * mm), (0 * mm, DOG_H * mm)]), 6 * mm)


class Bracket(Part):
    """The switch's bracket against its mounting face: its M3 through a slot 2mm free along the travel (x), a nut
    beyond, and the -C's post in a slot of its own, so the loosened switch slides along x to trip where trips says."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 6 * mm, 8.5 * mm)
        self.screw = Holes(hole.clearance(M3, slot=2 * mm, along="x"),
                           at=[xyz(x=-6.5 * mm, z=4 * mm)]).through(self.body.back)
        self.post = Holes(hole.clearance(M3, d=3.1 * mm, slot=2 * mm, along="x"), 2 * mm,
                          at=[xyz(x=6.5 * mm, z=4 * mm)]).through(self.body.back)


class Axis(Assembly):
    flat = 8  # the dog's flat, mm: at least t + d past the trip

    def build(self):
        self.base = Block(260, 100, 10).at(100 * mm, 0 * mm, -10 * mm)
        self.carriage = Block(40, 30, 20).at(20 * mm, 0 * mm, 2 * mm)
        self.stop = Block(6, 5, 22).at(155 * mm, 12.5 * mm, 0 * mm)  # the hard stop, 112mm along
        ramp = DOG_H / math.tan(math.radians(RAMP))
        # the switch's tip meets the ramp at 101mm of travel and is pressed PRESS on the flat
        meets = (DOG_H - PRESS) / math.tan(math.radians(RAMP))
        front = 130 - 101 + meets
        self.dog_at = Datum.frame(at=((front - ramp - self.flat) * mm, 3 * mm, 22 * mm), normal="-y")
        self.dog = Dog(self.flat).on(self.dog_at)
        self.switch_at = Datum.frame(at=(130 * mm, -3.5 * mm, (22 + DOG_H - PRESS + 16.5) * mm), normal="-z")
        self.switch = LimitSwitch("D2HW_ROLLER", adjusted=True).on(self.switch_at)  # set on its bracket's slots
        self.bracket = Bracket().at(130 * mm, -6.5 * mm, 37.3 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(0 * mm, 100 * mm), carried=[self.dog])

    def checks(self):
        yield mech.trips_ok(self.switch, self.slide, "high", speed=100 * mm / s, accel=1000 * mm / s**2,
                            homing=cnc.GRBL)

__main_part__ = Axis
```

1. **No false trip inside the travel:** the earliest the switch may operate (its depression less `t`) is at or past the travel's end.
2. **Trips in time:** the latest trip plus `d` is at or before the hard stop.
3. **Not crushed:** from the trip to where the axis stops, the actuator is pressed at most 90% of its least overtravel (Omron's FAQ). A dog's flat holds a roller lever past its release point, so the flat must run at least `t + d` past the trip; a proximity or slot sensor has no overtravel, only a gap: the target stays within its assured distance (`sa` times the target's material factor: aluminium 0.4 from ifm and Pepperl+Fuchs) and never touches its face.
4. **The pull-off clears the release band:** `pull_off > md`. grbl's and FluidNC's 1.0mm default (`$27`, `pulloff_mm`) fails a V-156 (md 1.5mm), and the message says which `$27` to set (`trips(..., pull_off=1.6*mm)`).

And a fifth, off the line: a striker that presses the actuator's envelope deeper than its contact line accounts for (a bolt head beside the dog, a part that clips the lever from the side) fails **struck off its line**, naming the part and the move that clears it.

What is measured:

- **Where the switch operates.** The actuator's contact line (its `actuator` port, along its stroke) is cast against the strikers at each pose past the end, giving the depression; the switch operates where it reaches the row's `op`. The strikers are the slide's part and `carried=`, or `striker=` (a still dog when the switch rides the slide). A line that never meets a striker fails "not struck", with how far off the line the striker passes.
- **The hard stop.** The slide's moving parts are swept past the end for the first touch of a still part other than the actuator (the switch's case counts), searched to the latest trip plus `d` plus 3mm. None found: the axis has room, and the record says so. A contact already there at the travel's end (a pair a `turns` in the same `checks()` lets touch) is swept too, and stops the axis where it deepens; one that only rubs is carried. Such a contact needs a `mech.turns_ok` of the same slide beside the `trips`, to judge it over the travel: without one, `trips` fails **carried contact**, naming the pair.
- **The trip tolerance `t`:** the row's operating tolerance plus the mount's, the mount's taken both ways, along the actuator's line and across it along the travel. That is Omron's general ±0.4mm for holes on a printed host, ISO 2768-m of the hole's distance from its host's datum for a machined one, and none under `LimitSwitch(..., adjusted=True)`: a slotted mount set at assembly, which the fab pack's build order notes as a step. `trips` reads that mount and holds it to it: the screws between the switch and its host, or between its host and the next part (a plate on slots, the switch round on it), pass through slots along the travel (`hole.clearance(M3, slot=2*mm, along="x")`, within 5° of it), each screw free at least the round hole's tolerance each way, and a locating post sits in a slot too; a mount that cannot move fails `adjusted=True`, naming the slot to cut (`slot=`, `along=`) or `adjusted=False`. A sensor's mount is read the same way: `adjusted=True` with no screw along a slot fails. A sensor's trip is spread by IEC 60947-5-2: it may operate anywhere from `sa` times its factor to 1.21 times `sn` times it from its face.
- **Speed and acceleration:** `speed=` and `accel=` are the axis's rapid, or the `mech.drives_ok` declared on the same slide in the same `checks()` (`speed=self.x.speed, accel=self.x.accel` for a stage's own). `seek_only=True` reads grbl's 500mm/min homing seek instead, for a machine whose soft limits keep rapids off the switch; the record then says the design depends on soft limits being on, and the fab pack's build order gives each such switch a commissioning note (grbl's `$20=1` with homing on and `$130` to `$132` the travel, the homing seek `$25` at most the seek it was checked at) and `GAPS.md` a line, since no part holds the controller's settings.

`turns` leaves a switch's actuator to `trips`, for the strikers `trips` names, on a sweep along its slide: a lever pressed at the travel's end by design is not a collision. The case stays swept, so a striker that hits the switch's body still fails `turns`.

The table is the arithmetic at the router's numbers, 100mm/s at 1000mm/s² (`d` = 5.0mm), and at the homing seek (`d` = 0.035mm). A head-on lever has 0.9·ot − 2t of overtravel left to stop in, and passes where that is over `d`:

```
row               ot   md   room slotted room printed  rapid  seek only      dog flat t+d, slotted  printed
SS-5GL             1    1        -0.70mm      -1.50mm  fails  fails                          5.8mm    6.2mm
D2F-L           0.55  0.5        -2.50mm      -3.30mm  fails  fails                          6.5mm    6.9mm
V-156-1C25       1.6  1.5        -0.96mm      -1.76mm  fails  fails                          6.2mm    6.6mm
D2HW_LONG_HINGE  2.5  0.8         0.65mm      -0.15mm  fails  slotted only                   5.8mm    6.2mm
D2HW_ROLLER      1.9  0.5         0.71mm      -0.09mm  fails  slotted only                   5.5mm    5.9mm
```

Every head-on lever fails at rapid. So a head-on lever is a homing switch at seek speed behind soft limits (`seek_only=True`, on a slotted mount); a hard limit at rapid is a roller lever struck by a dog with a flat of at least `t + d` (the example above passes with 8mm; with `flat = 4` it fails "not crushed", the lever releasing before the axis stops), or a proximity sensor: an LJ12A3-4-Z/BX (sa 3.2mm) senses an aluminium target within 1.28mm of its face and must never touch it.

## 6. Advice, not checks

- **Wire NC.** A broken NC wire reads as a trip; a failed NO switch lets the machine crash (grbl's wiki, "Use NC switches"). `LimitSwitch` wires NC by default, and `wiring="no"` warns `limit-no`.
- **Fuses** are advice (a short-circuit current is not checked): Littelfuse asks that a fuse run at no more than 75% of its rating, so 1.33 times the continuous current; a DC branch needs a DC-rated fuse (its 218 series lists no DC rating), and a supply's output fuse protects the wire, not the supply.
- **A powered sensor on a board's 5V header.** The LJ12A3 (6 to 36V) cannot run from the DLC32's 5V pin; it needs a 12 or 24V feed of its own, its NPN output pulling the board's 3.3V node to ground. The DLC32's manual says 5V inputs; its schematic pulls them up to 3.3V.
- **Mains wiring and electrical safety** (the inlet, the fuse, the switch, earth bonding, creepage and clearance, an enclosure's IP rating), VFD and AC spindles, shielding, noise and debounce, the enclosure's heat (`ambient=` is given, never computed) and short-circuit current are not checked.


## 7. Wiring to the pin

A cable joins two ports, but a port is several terminals: the DM556T's control block is PUL+, PUL-, DIR+, DIR-, ENA+ and ENA-, the DLC32's step header E, S, D and G. W5 says which core of each cable lands on which terminal, and `wiring_ok` holds it pin by pin. The full reference is `uv run aicad help wiring`.

- **Pins.** A port's terminals are its `pins=`, in the order the part prints them, each a `Pin(name, role, *, net=None, level=None, firmware=None, source=None, open_ok=False)`: `role` one of `+`, `-` (a rail and its 0V), `L`, `N`, `PE`, `coil` (a winding's end, `net` its `A+`, `A-`, `B+` or `B-`), `out` and `in` (a single-ended signal, `net` the signal: `step`, `dir`, `enable`, `pwm`, `limit`, `speed`), `in+` and `in-` (an opto input), `com`, `no`, `nc` and `unused`. `level` is an output's high volts, an input's window, or an opto's volts and current window (the DM556T's 4 to 5V, 7 to 16mA, typical 10mA); `firmware` the controller's own name (`"I2SO.1"`, `"gpio.36"`); `open_ok=True` a pin its maker lets stay unconnected (the DM556T's ENA: "By default it is left UNCONNECTED (ENABLED)"). The catalogue's supplies, drivers, boards, switches, motors' leads, spindles, speed controllers and mains parts carry theirs, sourced. A port with `power=` and no `pins=` gets pins derived from its `Power`, labelled assumed; pins that disagree with the `Power` are refused (`bad-pin`). Inside a part every `-` is one node (its ground plane) unless the port is `isolated=True` (an opto input, a Mean Well output) or `common=False` (a low-side switched output).
- **Landing by role.** With no `wiring=`, each pin at one end pairs with the pin of its role and net at the other: `+` to `+`, a coil to its phase, a step output to the step input (`S` to `PUL+`), an opto's `in-` to the output part's `-` (one core, bridged across every such `in-`: `G` to `PUL-` and `DIR-`), a switch's `com` to the input's `-` and its `nc` to the `in`. Optional pins pair while cores remain; cores left over are spares, cut back at both ends. A match that is ambiguous is refused at the cable's line (`bad-wiring`), naming a `wiring=` that lands it.
- **Declared.** `Cable(..., wiring={core: (pin at end a, pin at end b)}, spare=(...))`, by core number or colour; a tuple at one end is a bridge, `None` leaves that end unlanded. A junction (a `Terminal` housing with no pins or `Power` of its own, the router's `x_join`) carries pins 1 to n through which a net runs.

The bay of section 3, with its step cable and `wiring_ok`:

```python
"""A driver bay wired to the pin: the guide's bay with its step cable, every core landed by matching."""
from aicad import Assembly, deg, mm
from aicad.kits.cnc import MKS_DLC32, Board
from aicad.kits.devices import LimitSwitch, PowerSupply, StepperDriver
from aicad.kits.mech import Nema
from aicad.kits.wiring import Cable, electrics_ok, wiring_ok


class WiredBay(Assembly):
    ambient = 40  # the bay's air in °C

    def build(self):
        self.psu = PowerSupply("LRS-350-48").at(670 * mm, 75 * mm, 0 * mm, -90 * deg)
        self.driver = StepperDriver("DM556T").at(500 * mm, 300 * mm, 0 * mm)
        self.motor = Nema(23, model="23HS22-2804S").at(540 * mm, 127.3 * mm, 55.5 * mm, 180 * deg)
        self.board = Board(spec=MKS_DLC32).at(250 * mm, -22 * mm, 0 * mm)
        self.psu24 = PowerSupply("LRS-50-24").at(354 * mm, -180 * mm, 0 * mm)
        self.switch = LimitSwitch("D2HW_ROLLER").at(180 * mm, 60 * mm, 0 * mm)
        self.feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.driver.dc_in))
        self.lead = Cable("CF9_4X05", ends=(self.motor.lead, self.driver.motor))
        self.feed24 = Cable("CF9_4X05", ends=(self.psu24.dc_out, self.board.dc_in))
        self.limit = Cable("CF9_3X014", ends=(self.switch.contacts, self.board.x_limit))
        self.step = Cable("CF9_3X014", ends=(self.board.x_step, self.driver.control))

    def checks(self):
        yield from electrics_ok(self, ambient=self.ambient)
        yield from wiring_ok(self)

__main_part__ = WiredBay
```

Every core lands by matching. `wiring_ok` passes: the step cable lands `S` on `PUL+`, `D` on `DIR+` and `G` on `PUL-` and `DIR-` bridged, the board's `E` and the driver's ENA left open; the limit cable `COM` on `GND` and `NC` on `IO36`, the header's 5V open and one core spare; each feed a DC pair, two cores spare; the motor's `BK GN RD BU` (`A+ A- B+ B-`, its stock lead's colours) on the driver's phases. Its `rated` lists the bridged `PUL-` (the DM556T's P1 names no `Socket`, so what it takes is not read). The same cable declared lands the same nets; swap its first two cores and `polarity` fails "step onto dir: ... swap cores 1 and 2 of step":

```python fragment
self.step = Cable("CF9_3X014", ends=(self.board.x_step, self.driver.control),
                  wiring={1: ("S", "PUL+"), 2: ("D", "DIR+"), 3: ("G", ("PUL-", "DIR-"))})
```

`yield from wiring_ok(self, rated="list")` yields one record per rule per subject:

- **`landed`**, per cable: every core lands at both ends or is a spare; every pin a circuit needs has a core (a load's `+` and `-`, an opto's `in+` and `in-`, all four coils, a switch's `com` and its wired contact); a pin with more conductors than its socket takes fails, naming a twin ferrule or a bigger block.
- **`cores`**: the cores the landing needs against the cable's: a declared ENA on a 3-core step cable fails "4 cores needed, the cable has 3", naming a 4-core cable.
- **`polarity`**, per net: no `+` on a `-` ("a short" within one part, else "reversed"), `L`, `N` and `PE` only on their own, no two outputs, no output on a rail, no step onto dir, no opto reversed ("its LED never conducts"), each winding on one driver phase ("the motor will not turn"); a winding the other way round passes with the warning `winding-reversed`.
- **`levels`**: the forms fit (PWM on a 0-10V input fails naming a converter), the output's high inside the input's window; at an opto its rated volts passes, over it fails naming the series resistor its maker gives, under its high window fails (3.3V on the DM556T), and where a figure is unpublished the net goes on `rated`'s list.
- **`reference`**: a single-ended input shares a net with its output's `-`, else "no return: the signal floats".
- **`firmware`** and **`rated`**, once: the board pins landed with their firmware names; the derived pins, levels not read and fits not read, listed and passing (`rated="all"` fails while any remains).

The outputs read the landing: `aicad drawing parts/bay.py --wiring` draws the wiring diagram (`drawings/wiring.svg`, `.pdf`, `.png`), each part a box of its pins labelled with their destinations; the fab pack (`aicad export parts/bay.py --format fab`) writes `wiring.md`, per cable each core's colour, its pin at each end and its terminal, per part a terminal table of what lands on each pin and where it comes from, its `drawings/wiring.svg` and `.pdf`, and in the BOM each bridge's link wire and each twin ferrule. The bay checks no cable runs, so its `wiring.md` says its terminals are not read (no `cables_ok`); a machine whose runs `cables_ok` checks gets each end's terminal, and `--format cables` writes the same `<root>.wiring.md` beside its cut list and a WireViz harness drawn to the real pins (bridges as loops). With `controller_ok`, the pack adds a FluidNC file with the pins the cables land on (no `NO_PIN` on a landed pin) and the controller README's commissioning list (continuity per net, the earth by the protective bonding test, polarity per supply). `examples/router` lands 34 cables this way, none declared (its docstring's "The wiring").

[Cable runs](cables.md) are the cables themselves: routing, chains, clips, the cut list and the harness.

## 8. Electronic circuits

The checks above rate a machine's wiring. What a circuit does (the voltage at a divider, the ripple a capacitor leaves, how warm a transistor gets) is worked out by the `circuit` kit, which runs [ngspice](https://ngspice.sourceforge.io) as a separate program (Ubuntu: `apt install ngspice`). Its components are things of the design, joined at their pins with `connect`:

```python fragment
"""A battery warms a plate through a switch: the heater's volts and heat, and how warm the plate gets."""
from aicad import Assembly, Box, Part, Sim, V, W, connect, given, limit, mm
from aicad.kits import circuit, thermal


class HeatedPlate(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 5 * mm)
        self.heater = circuit.Resistor(ohms=14.4, within=0.05, most_watts=15 * W, celsius=(20, 90))


class Warmer(Assembly):
    def build(self):
        self.plate = HeatedPlate()
        self.battery = circuit.Supply(volts=12 * V, ohms=0.05, within=0.05)
        self.key = circuit.Switch()
        self.ground = circuit.Ground()
        connect(self.battery.plus, self.key.a)
        connect(self.key.b, self.plate.heater.a)
        connect(self.plate.heater.b, self.battery.minus, self.ground.pin)
        limit(self.plate.heater.a, "voltage", at_least=10 * V)

    def sims(self):
        yield Sim("flat", given(self.battery, emf=10.5 * V))


__main_part__ = Warmer
```

`aicad analyse` prints every pin's voltage and every component's current and heat, each with its range over what `within=` and `celsius=` allow. A `limit` holds them at rest and in every sim: one that is past its limit all over its range fails, and one whose range crosses it warns `limit-band`. A component made in a part's `build()` gives its heat to that part, so a `thermal.network` has it; `circuit.temps_ok()` then holds the part to the temperatures its circuit was solved at. `circuit.starts_ok` holds the first moments after the supplies come on: by when a voltage is there, how far it overshoots, how large the inrush is.

A switching converter is held by its ripple (`limit(self.load.plus, "voltage_swing", at_most=0.05 * V)`, peak to peak) and by `circuit.loses_ok(self.load, at_most=5 * W, efficiency=0.9)`, what the circuit turns into heat on the way to its loads. Both rest on four things that a schematic leaves out:

- **The coil under load.** A coil's datasheet inductance is the one at no current. Give its curve, `circuit.Inductor(henries=50e-6, falls=((5 * A, 0.9), (10 * A, 0.7)))`, or what it is wound on, `circuit.Inductor(turns=23, core=circuit.T106_26)`, which adds the core's loss by its maker's curve. With neither, the inductance is taken as the same at any current and the check's record says so. A coil that carries more than its curve is known to has no answer.
- **What is known loosely.** `circuit.Between(0.011, 0.02, 0.045)` is a value's least, likely and most, for a capacitor's `ohms=` as for its `farads=`; a `Device`'s goes by its model's own name, `values={"RS": circuit.Between(0.03, 0.04, 0.056)}`.
- **Both transistors off.** `circuit.SquareWave(every=, on=, after=)` comes on late, so that two gates of one period leave a dead time between them.
- **Where it begins.** A converter that feeds its own driver can run or stay off. `circuit.Capacitor(begins=12 * V)` says which; without it, the circuit is found off.

An answer is held to three tests of aicad's own before it is used: no coil is past its curve, the currents at every junction add up, and every component follows its own law. A circuit that ngspice finds no answer for, or that never settles, is a failed check (`program-unsettled`).

It does not say how a circuit answers to frequency, and it has no control loop (a converter's `on=` is found by hand), no transformers, no noise and no board copper. `aicad help circuit` lists the components and the rest of what is not read.
