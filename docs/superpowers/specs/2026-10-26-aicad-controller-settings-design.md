# Controller settings (design, 2026-10-26)

## Why

The buildability assessment (`/mnt/project-files/renders/buildable/STATUS.md`, gap 2) found no controller
configuration in the fab pack. The router's X and Y limit switches pass `mech.trips` with `seek_only=True`: at the
rapid their stopping distance runs past the hard stop, so the design depends on soft limits (`$20=1`, homing `$22=1`,
`$130` to `$132` the travel) and a homing seek of at most 500mm/min. Today that is two build-order notes. A wrong
setting is a rapid into a hard stop.

The model already holds every figure the settings need: the motor and its full steps, the screw's lead or the
pulley's pitch, the speed and acceleration `drives` checked the torque and the critical speed at, the stroke, which
end each switch marks and where it trips, its pull-off, its wiring (NC or NO), and which board output and input each
driver and switch is wired to. What is missing is the driver's microstep setting, which is a switch on the driver.

## Principles

- **Read, never typed.** Every setting comes from a declaration, a catalogue row or a measured record, and the file
  says which. A setting the model cannot give is a commissioning step in the README, never a guess.
- **Generic.** Any machine whose board has `<axis>_step` outputs wired to `StepperDriver`s, each driving a `Nema`
  with a `drives`, gets settings. The router is the showcase.
- **Additive.** A new check, `controller_ok`, and new files in the fab pack. Nothing existing changes meaning; the
  mains-side work in a parallel thread is not touched.

## 1. Declaring it

```python
yield controller_ok(self)                       # the machine's own checks()
yield controller_ok(self, firmware="grbl")      # an AVR grbl 1.1 board
```

`controller_ok(machine, *, board=None, firmware="grbl_esp32", tool=None)`. `board` defaults to the one `Board` below the machine
with `<letter>_step` ports; two such boards are refused, naming `board=`. `firmware` is a row of
`aicad.parts.controller.FIRMWARES`:

| row | settings dialect | step rate ceiling | source |
|---|---|---|---|
| `grbl` | grbl 1.1 `$` numbers | 30kHz | gnea/grbl README |
| `grbl_esp32` | the same `$` numbers (MKS DLC32 stock firmware) | 120,000 steps/s | bdring/Grbl_Esp32 README; MKS-DLC32-FIRMWARE `SettingsDefinitions.cpp` for the numbers |
| `fluidnc` | YAML (`axes:`) | not read | FluidNC `Axis.cpp`, `Homing.h`, `Motor.cpp` for the keys |

The default is `grbl_esp32` because the catalogue's one board with ports is the MKS DLC32, which ships with MKS's
Grbl_Esp32 fork (decision: the board's stock firmware, so the pack works without reflashing).

`StepperDriver(..., microsteps=8)` (new, default 0: not set). `NemaSpec.full_steps` (new, default 200: a 1.8deg hybrid
stepper, typical; every catalogue motor is one).

## 2. What it measures

At measure time (pure Python over the built tree), the check collects the `drives` and `trips` declared in the
machine's own `checks()` (its siblings) and in every part below it (each part's `checks()` read again, as
`records_of` does for `step_note`s). Then, for each board port `<letter>_step` on a signal circuit:

1. the circuit's load is a `StepperDriver`'s `control`; the driver's `motor` circuit reaches a `Nema`'s `lead`
   (through any junctions); that motor has a `drives` (else fail, naming `mech.drives(...)`).
2. `microsteps` is set on the driver (else fail, naming `microsteps=`).
3. steps/mm = full steps x microsteps / travel per turn (a screw's lead; a belt's pulley, pi x PD).
4. the slide's world direction lies along the letter's axis within 5deg (else fail: build the machine with its axes
   along the root's x, y and z). The machine axis is the tool's motion relative to the work (ISO 841): a slide that
   carries the work (not the `tool`, by default any `EndMill` or `Spindle`, while another slide carries it) counts
   the other way. No driven slide carrying the tool fails, naming `tool=` (a pen, a laser head).
5. step rate = steps/mm x the drives speed, at most the firmware's ceiling (else fail: fewer microsteps or a slower
   axis).
6. the `trips` on the same slide gives homing: its end in machine terms (`$23` bit set when the axis homes toward
   negative), its pull-off, its seek (`seek_only`: grbl's 500mm/min; else the speed it was checked at). Its switch's
   contacts must be wired to the board's `<letter>_limit` input (else fail, naming the input it reaches; two NC
   switches in series on one input are one circuit, each a source). No `trips` on an axis fails: soft limits need
   homing; two on the input at opposite ends fail (which one homes is not in the model).
7. every switch NC, or every switch NO: `$5` is one bit (NC: 1, grbl's wiring wiki). Mixed fails.

The record's inputs carry each axis's figures with their provenance; the message summarises them.

## 3. The fab pack

`controller/` beside `power.tsv`, written when the build has a passing `controller_ok`:

- `grbl-settings.txt`: one `$n=value` line each, a `;` comment saying where it came from (`$0`-`$2`, `$4`, `$6` left
  at the firmware's own: not derived). `$130`-`$132` = stroke + the switch's earliest trip past the travel's end
  (a new `trips` record input, "earliest past the end", measured along the travel: a lever's `t` is in depression,
  which a dog's ramp turns into more travel): grbl and Grbl_Esp32 measure the soft range from the trip point, so the
  far soft limit then lands at or inside the far end of the travel.
- `fluidnc-axes.yaml`: the `axes:` block with `steps_per_mm`, `max_rate_mm_per_min`, `acceleration_mm_per_sec2`,
  `max_travel_mm` (from the pulled-off point: the grbl figure less the pull-off), `soft_limits`, `homing:` (cycle:
  Z alone first, then the others; `positive_direction`, `mpos_mm: 0`, `seek_mm_per_min`, `feed_mm_per_min`) and per
  motor `hard_limits` and `pulloff_mm`. The pins are the board's: `NO_PIN` here, a line in `GAPS.md`.
- `README.md`: what each file is for, the derivation table, and the commissioning steps the model cannot do: the
  motor directions (`$3`: jog +1mm and check each axis moves the tool +), the limit inputs with switches released
  and pressed (`?` reports `Pn:`), the driver's DIP switches set to the microsteps (its switch table not read), and
  the first homing at a slow seek with a hand on the e-stop.

`GAPS.md` gains: the FluidNC pins, and each driver's microstep switch table not read. The seek_only commissioning note
in the build order now points at `controller/grbl-settings.txt`.

## 4. The router

`controller_ok(self)` in `Router.checks()`; the three DM556Ts at `microsteps=8`: 1600 pulses a turn, 400 steps/mm on
the SFU1204's 4mm lead (2.5um a step, a twentieth of the axis's 56um of play) and 40kHz at 100mm/s, a third of
Grbl_Esp32's ceiling (decision: the lowest common setting whose step is far under the play, leaving step-rate room
for a faster axis).

## 5. Tests

- unit: the derivation on the router (steps/mm, rates, homing mask, travel), each failure (no microsteps, no drives,
  no trips, a switch on the wrong input, mixed wiring, step rate over the ceiling, a skewed axis), the writers' text.
- fab pack: the files exist and agree with the record; the README; the gaps.
- fuzz (Hypothesis, `ci` and `fuzz` profiles): steps/mm and travel invariants over leads, microsteps, strokes and
  trip offsets: steps/mm x travel per turn = full steps x microsteps; the far soft limit never lands past the far end;
  the homing mask bit agrees with the machine direction.

## Outcome

Built as above on branch `claude/project-thread-67xiiy`, with these changes from the review:

- `controller_ok(tool=)`: the part that does the work. With none named and no `EndMill` or `Spindle` on a driven
  slide, the check fails rather than guess which slides move the work (a plotter's or a laser's bed would otherwise
  home the wrong way).
- The max travel reads a new `trips` input, "earliest past the end", measured along the travel: the record's `t` is
  in depression, which a dog's ramp turns into more travel, so "past the end" less `t` overstated it.
- Two NC switches in series on one input are found (the circuit's `sources`); two switches at opposite ends of one
  axis on its input fail (which one homes is not in the model).
- The pack finds the record by its first input (`controller.MARK`), so `controller_ok(name=...)` still writes
  `controller/`; the seek_only gaps and notes change only for the switches the settings cover.

The router: three DM556Ts at 8 microsteps, 400 steps/mm, `$23=3` (X and Y home -, Z +), `$130`-`$132` 300.136,
300.636 and 87.601mm. Fab pack 171 files, 68 gaps. Renders and `STATUS.md`: `/mnt/project-files/renders/controller/`.
No OCCT issue found (130-139 unused).

**Carry-overs**

1. A geared drive: `drives` sizes the last stage alone (`via=` its screw or belt), so a reduction before it is not in
   steps/mm. Give `drives` (or `controller_ok`) the ratio.
2. The DLC32's FluidNC pin map (I2S outputs): not fetched, so `fluidnc-axes.yaml` has `NO_PIN`.
3. The drivers' microstep switch tables (DriverSpec has none) and the motors' directions (`$3`): bench steps in the
   README and lines in `GAPS.md`.
4. Not written: `$0`, `$1`, `$2`, `$4`, `$6`, `$24`, `$26` (the firmware's defaults); `$1=255` for an axis that
   back-drives unpowered could read `drives`' holding rule.
5. A board's rotary outputs (`a_step`) fail: rotary axes' settings are not derived.
