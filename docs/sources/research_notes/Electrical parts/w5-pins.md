# Pins of the catalogue's electrical parts (W5, 2026-10-28)

What W5 Task 4 read for the catalogue parts' terminals (`Pin`s on their ports), with where each fact comes from. Every
pin set carries its `Source` in each `Pin.source`, its kind first (`maker:` where the maker prints the terminals,
`typical:` where the names or roles are common practice or assumed). Fetched by plain HTTP (curl, WebFetch's text).

## StepperOnline DM556T (maker)

Sources: <https://forum.linuxcnc.org/media/kunena/attachments/25467/DM556T.pdf> and
<https://www.stepperonline.co.uk/download/DM556T.pdf> (both HTTP 200; omc-stepperonline.com failed).

- §2.1 table: "Logic signal current 7 10 16 mA" (min, typ, max); "Minimal pulse width 2.5 - - μS"; "Minimal direction
  setup 5.0 - - μS"; "Supply Voltage 20 24 - 48 50 VDC".
- §3.1 P1: PUL+, PUL-, DIR+, DIR-, ENA+, ENA-. "PUL+ ... 4-5V when PUL-HIGH, 0-0.5V when PUL-LOW ... Add a resistor
  for current-limiting at +12V or +24V input logic voltage (1K for +12V, 2k for +24V). The same as DIR and ENA
  signals." "ENA ... By default it is left UNCONNECTED (ENABLED)."
- §4: Figure 2 "Connections to open-collector signal (common-anode)", Figure 3 "Connections to PNP signal
  (common-cathode)": opto inputs, so the control port is `isolated=True`.
- §3.2 P2: "GND Power supply ground connection. +V Power supply positive connection." Motor: "A+, A- Motor Phase A
  connections." "B+, B- Motor Phase B connections."

Taken: P1 as three `in+`/`in-` pairs on nets step, dir and enable, PUL+'s (and DIR+'s, ENA+'s) level
`(5V, (7mA, 16mA))`; P2's `+V`, `GND` and the four coil ends. The DM556 (its P2 names, `+Vdc`, from the Leadshine
manual, LEADSHINE_BLOCK) and the DM542T take the same P1 layout, labelled typical, their level unpublished.

## FluidNC's MKS DLC32 config (typical)

Source: <http://wiki.fluidnc.com/en/hardware/3rd-party/MKS_DLC32> (HTTP 200). A contributed K40 laser config
(2022-12-27, "by Tong"); the page warns of incorrect third-party edits; its pin table is headed "latest Version of
hardware (V 2.1)"; the board has only I2SO.0 to 7. So its names are labelled **typical**, not the maker's.

- i2so: bck_pin gpio.16, data_pin gpio.21, ws_pin gpio.17. shared_stepper_disable_pin: I2SO.0 (one enable for all
  drivers).
- X: step I2SO.1, dir I2SO.2, limit_neg gpio.36. Y: step I2SO.5, dir I2SO.6, limit_neg gpio.35. Z: step I2SO.3, dir
  I2SO.4, limit_neg gpio.34 (axis order by the page's pin table).
- probe pin gpio.22. spindle/laser PWM output_pin gpio.32 (the MKS schematic's IO32), pwm_hz 5000.
- FluidNC's GitHub firmware sources were robots-blocked: not cross-checked.

## The MKS DLC32 V2.1 pin sheet (maker)

Source: the pin sheet already cited (MKS_PIN), <https://raw.githubusercontent.com/makerbase-mks/MKS-DLC32/main/MKS-DLC32-main/hardware/MKS%20DLC32%20V2.1_003/MKS%20DLC32%20V2.1_003%20PIN.pdf>,
rendered at 200dpi and read 2026-10-28. Its labels agree with FluidNC's config on the inputs:

- X-, Y-, Z-, Probe headers: "5V GND IO36", "5V GND IO35", "5V GND IO34", "5V GND IO22".
- SPINDLE (J7): "IO32" over "12/24V". TTL (S-TTL-V, J18): "IO32 GND 12/24V" (the schematic's pin 3 is LC-0, IO32's
  5V PWM, so pin 1 is 12/24V).
- "E S D G" under each driver socket; X-, Y1-, Y2-, Z-MOTOR "2B 2A 1A 1B"; POWER DC12V/24V (J1).

Taken: the limit inputs' level `(0V, 3.3V)` (the schematic's pull-up to +3V3 through a series resistor; the ESP32's
own thresholds not read); E S D G at 5V (U3 at +5V); J7's IO32 an open-drain `out` (net pwm, no level: it switches the
spindle's return to GND by Q1) beside its `+` 12/24V; J1 centre positive (assumed).

## SparkFun EiBotBoard v2.3 board file (maker)

Source: <https://raw.githubusercontent.com/sparkfun/EiBotBoard/master/Hardware/EiBotBoard-v23.brd> (HTTP 200),
each element's contactrefs read from the file's signals:

- J7 (POWER_JACK_SMD): VIN0 (N$6, to the input), GND (and P$4 GND). EBB_SCH: "center positive. 9V to 30V DC".
- JP9 (MOTOR1, MOLEX-1X4): pads 1 to 4 M1_OUT1B, M1_OUT1A, M1_OUT2A, M1_OUT2B; JP10 (MOTOR2) M2_* the same.
- JP1 (B1): pad 1 GND, 2 5V_SVO, 3 RB1.

Taken: OUTxA a phase's + end and OUTxB its - end (assumed), so pad 1 is A-. The 17HS19's plug (its pin 1 A+, black)
pushed straight on lands winding A reversed: the motor turns the other way (W5's `polarity` rule is to say so; swap the
two or invert the axis in firmware). JP1's RB1 (the pulse) is not a pin of the servo's power port.

## Not reached, so typical

- igus CF9 and CF10 core colours: igus.eu/product/CF9 and /CF10 (WebFetch) show only the core-count selector, their
  technical data and downloads collapsed; the chipdip datasheet mirrors and igus' hosts were refused by the proxy.
  The igus rows keep numbered cores (`cable_data.IGUS_CORE_COLOURS`).
- TowerPro SG90's wire colours (towerpro.com.tw refused): brown ground, red +, orange signal, typical.
- Omron basic switches' terminal markings (COM, NC, NO), the proximity sensors' lead colours (IEC 60947-5-2's
  brown +, blue -, black output), the slot sensors' terminals, the Schurter KD's tabs (L, N, PE), the contactors' and
  buttons' terminal numbers (IEC 60947-1 Annex L, 60947-4-1, 60947-5-1: 1/L1 to 6/T3, A1/A2, 11-12 NC, 13-14 NO),
  the kit governor's and PWM board's terminals, a spindle's + and -, the 23HS22's lead (no colours in its row): each
  labelled typical in its pin set's source.
