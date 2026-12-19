# Limit switches, endstops and homing sensors: raw notes (electrical parts milestone)

Scope: catalogue data for the switches a desktop CNC router uses to home and to stop at the end of travel, plus the controller and firmware practice that sets where they go. Retrieved 2026-10-23. Dimensions in mm unless stated.

How to read the source labels. "Maker PDF" means the maker's datasheet was opened and read through WebFetch (the fetch tool's text extraction; drawings came through as unlabelled numbers, so any "L x W x H" read off a drawing is marked "callout, unlabelled"). "Maker source" means a file from the maker's own GitHub repository, cloned and read directly. "Reseller" means a distributor or shop page; those figures carry the reseller's name. "Derived" means my arithmetic. omronfs.omron.com refused curl through the session proxy (403 at CONNECT) but served WebFetch; tme.eu served one page and refused two; wiki.fluidnc.com refused both (robots for WebFetch, proxy policy for curl), so FluidNC defaults come from its source on GitHub. components.omron.com FAQ URLs now 302 to aratas.com, a site carrying Omron's FAQ IDs and Omron theme files; I treat it as Omron's component FAQ under a new name.

## 1. Mechanical microswitches

### Omron SS (subminiature), [maker PDF en-ss](https://omronfs.omron.com/en_US/ecb/products/pdf/en-ss.pdf)
- Models: SS-5 (5 A), SS-01 (0.1 A), SS-10 (10.1 A), SS-5F. Actuators at 0.49 N: pin plunger (SS-5), hinge lever (SS-5GL), simulated roller lever (SS-5GL13), hinge roller lever (SS-5GL2). Long hinge lever SS-5GL111 at 0.39 N. Suffix -F: low force, OF 0.16 N, RF 0.02 N.
- The first read called SS-5GL2 a hinge lever; the second read and the model-key table call it the hinge roller lever, and the FP/OP numbers matched in both reads.
- Operating characteristics (0.49 N, the fetch flagged the pin-plunger column as possibly misaligned):
  - SS-5 pin plunger: OF 0.49 N max, PT 0.5 max, OT 0.5 min, MD 0.1 max, OP 8.4 ±0.5 (alignment uncertain).
  - SS-5GL hinge lever: OF 0.49 N max, RF 0.06 N min, OT 1.0 min, MD 1.0 max, FP 13.6 max, OP 8.8 ±0.8.
  - SS-5GL13 simulated roller: same forces, OT 1.0, MD 1.0, FP 15.5 max, OP 10.7 ±0.8.
  - SS-5GL2 hinge roller: same forces, OT 1.0, MD 1.0, FP 19.3 max, OP 14.5 ±0.8.
  - SS-5GL111 long hinge (0.39 N): OT 1.2 min, MD 1.2 max, FP 16.8 max, OP garbled.
  - "RF reference values are for cases where the lever weight is not applied to the plunger."
- PT for lever models is not tabled. Derived: PT = FP - OP; for SS-5GL at nominal, about 13.6 - 8.8 = 4.8 max-side figure.
- Body: drawing callouts 19.8, 6.4, 8.8, 7.3, 2.9, 1.6 (unlabelled). 19.8 x 6.4 matches the common SS footprint; height not recovered. General tolerance "±0.4 mm applies to all dimensions" unless stated.
- Mounting: holes 3 x 1.6 dia (terminal holes in the PCB pattern) and mounting holes 2.35 (+0.075/-0.05) dia on 9.5 ±0.1 spacing; PCB reference 2 x 2.4 dia or M2.3 screw holes. M2.3 screws with plane or spring washers, 0.23–0.26 N·m. Mount on a flat surface (an uneven one deforms the housing).
- Lever: stainless t = 0.3; hinge lever drawing 14.5; simulated roller 15.8 with R1.3; hinge roller 4.8 dia x 3.2 polyacetal roller.
- Ratings (resistive): SS-5 125 VAC 5 A, 250 VAC 3 A; no DC rating for SS-5. SS-5F 250 VAC 3 A, 30 VDC 5 A. SS-01 125 VAC 0.1 A, 30 VDC 0.1 A.
- Life: mechanical 30,000,000 min (60 ops/min); electrical 200,000 min (30 ops/min).
- Contact resistance: SS-5 (0.49 N) 50 mΩ max. IP40. -25 to +85 °C.
- Terminals: solder, quick-connect #110 (T), PCB (D). Contact forms SPDT, SPST-NC (-2), SPST-NO (-3).

### Omron D2F (ultra-subminiature), [maker PDF en-d2f](https://omronfs.omron.com/en_US/ecb/products/pdf/en-d2f.pdf)
- Body 12.8 ±0.15 long x 5.8 ±0.15 wide; height not recovered from the PDF. [TME D2F-L](https://www.tme.eu/lu/en/details/d2f-l/microswitches-snap-action/omron-electronic-components/) (reseller): 12.8 x 5.8 x 6, lever 12.8, OF "1.47N" (that is the pin-plunger value; conflicts with the datasheet's 0.78 N for D2F-L), 3 A 125 VAC, 2 A 30 VDC, 1,000,000 cycles.
- Mounting: "2-2 dia. mounting holes" (PCB pattern), terminal pitch 5.08, spacings 5.08 ±0.1 and 6.5 ±0.1 (mapping to hole set not clear from extraction). M2 screws, 0.08–0.1 N·m.
- Characteristics:
  - D2F pin plunger: OF 1.47 N max, RF 0.20 N min, PT 0.5, OT 0.25 min, MD 0.12 max, OP 5.5 ±0.3.
  - D2F-L hinge lever: OF 0.78 N, RF 0.05 N, OT 0.55, MD 0.5, FP 10 max, OP 6.8 ±1.5.
  - D2F-L2 hinge roller lever: OF 0.78 N, RF 0.05 N, OT 0.55, MD 0.5, FP 16.5 max, OP 13 ±2.
  - D2F-L3 simulated roller: OF 0.78 N, RF 0.05 N, OT 0.5, MD 0.45, FP 13 max, OP 8.5 ±1.2.
  - "The operating characteristics are for operation in the A direction."
- Ratings: D2F 125 VAC 3 A, 30 VDC 2 A; D2F-01 30 VDC 0.1 A.
- Life: mechanical 1,000,000 min (60/min); electrical 100k/30k/10k by series (mapping unclear in extraction).
- Terminals: PCB straight, self-clinching (-T), right-angle (-A), left-angle (-A1), solder (-D3), compact solder (-D).

### Omron V (general-purpose basic), [maker PDF en-v](https://omronfs.omron.com/en_US/ecb/products/pdf/en-v.pdf)
- V-155-1C25 is the short hinge roller lever (not a hinge lever). Hinge lever models are V-152/V-162; V-153 is the long hinge lever; V-156 hinge roller lever.
- Characteristics (15 A, #187 quick-connect "C25" models, as listed):
  - V-15-1C25 pin plunger: OF 1.96 N max, RF 0.49 N min, PT 1.2, OT 1.0, MD 0.4, OP 14.7 ±0.4.
  - V-155-1C25 short hinge roller: OF 2.35 N, RF 0.49 N, PT 1.6, OT 0.8, MD 0.6, OP 20.7 ±0.6. Lever 34 ±0.8 (drawing).
  - V-156-1C25 hinge roller: OF 1.23 N, RF 0.14 N, PT 4.0, OT 1.6, MD 1.5, OP 20.7 ±1.2.
  - V-153-1C25 long hinge: OF 0.69 N, RF 0.06 N, PT 9.0, OT 2.0, MD 2.8, OP 15.2 +2.6/-3.2. Lever 59.4 ±0.8.
- Body callouts 27.8, 10.3, 15.9 (unlabelled in extraction; the familiar V outline is 27.8 x 10.3 x 15.9). Mounting: two 3.1 dia holes or M3, 22.2 ±0.1 apart; M3 at 0.39–0.59 N·m.
- Ratings V-15: 15 A at 250 VAC resistive; 125 VDC 0.6 A, 250 VDC 0.3 A. No 30 VDC figure for V-15 (the 30 VDC 12 A rating is for V-21 DC models).
- Life: mechanical 50,000,000 min (60/min); electrical 300,000 min (30/min).
- Terminals: solder (A), #187 quick-connect (C2), #250 quick-connect (C).

### Omron D2HW (sealed ultra-subminiature, IP67), [maker PDF en-d2hw](https://omronfs.omron.com/en_US/ecb/products/pdf/en-d2hw.pdf)
- Mounting: posts 2.4 ±0.1 dia, or M3 tap. PCB pitch 5.08. Case "78% of conventional models".
- Characteristics (without posts / with posts where two sets):
  - Pin plunger: OF 0.75 N, RF 0.10, OT 1.4 (ref), MD 0.25, FP 11.2/7.2, OP 10.4 ±0.2 / 6.4 ±0.2, TTP 9.1/5.1.
  - Hinge lever (13 ±0.3): OF 0.75, RF 0.07, OT 1.6, MD 0.5, FP 12.8/8.8, OP 11.5 ±0.5 / 7.5 ±0.5, TTP 10/6.
  - Long hinge lever (20 ±0.3): OF 0.5, RF 0.03, OT 2.5, MD 0.8, FP 15.5/11.5, OP 13.3 ±0.8 / 9.3 ±0.8, TTP 11/7.
  - Simulated roller hinge lever: OF 0.65, RF 0.05, OT 1.9, MD 0.5, FP 16.5/12.5, OP 15.2 ±0.5 / 11.2 ±0.5.
  - Hinge roller lever: OF 0.65, RF 0.03, OT 1.9, MD 0.6, FP 15.3, OP 14 ±0.6, TTP 12.3.
- Ratings: 12 VDC 2 A, 24 VDC 1 A, 42 VDC 0.5 A, 125 VAC 0.1 A (one table says 100 VAC). Minimum load 5 VDC 1 mA.
- Life: mechanical 1,000,000 (30/min); electrical 100,000 (20/min). -40 to +85 °C. Terminals: PCB (D, DR, DL), solder (H), molded leads (M, MR, ML; 30 cm).

### Generic KW12-3 / KW11-3Z (hobby endstop boards)
- [solde.red 101411 KW12-3 via Mouser](https://www.mouser.com/catalog/specsheets/Soldered_101411%20microswitch%20kw12%203.pdf) (reseller sheet): "20 x 10 x 6 mm", 5 A, NO/NC, 5 g. Nothing on hole, travel, force or life.
- [domoticx KW11-3Z-2](https://domoticx.net/webshop/microswitch-3-polig-5a-250vac-met-lip-14mm-10t85-kw11-3z-2) (reseller): 20 x 10 x 6, 5 A 250 VAC, -40 to +70 °C, "lip 14mm" in the title (lever length, unconfirmed).
- No maker datasheet found. The 20 x 10 x 6 body matches the SS/D2F-family "subminiature" outline closely enough to guess a 9.5 hole pitch, but no source says so.

### ZF (Cherry) DC series
- [ZF subminiature DC datasheet URL](https://switches-sensors.zf.com/us/wp-content/uploads/sites/7/2023/11/Subminiature_DC_Datasheet_US_2023-11-01.pdf) returned a different page (DR/DG overview) with no DC tables. Not sourced.

## 2. Inductive proximity sensors

### Standard definitions, [Pepperl+Fuchs glossary](https://pepperl-fuchs.com/usa/en/39764.htm) (maker, citing EN 60947-5-2)
- Sn rated; Sr effective 0.9 Sn ≤ Sr ≤ 1.1 Sn (23 ±5 °C); Su usable 0.9 Sr ≤ Su ≤ 1.1 Sr (-25 to +70 °C, 85–110 % supply).
- Sa assured: 0 < Sa ≤ 0.81 Sn.
- Hysteresis H ≤ 0.2 Sr; typical P+F 5–10 % Sr.
- Repeat accuracy R ≤ 0.1 Sr (8 h).
- Standard target: square steel FE 360, 1 mm thick, side the larger of the sensing-face inner circle diameter or 3 Sn.
- Reduction factors vs FE 360: construction steel 1, aluminium foil 1, stainless 0.85, aluminium 0.4, brass 0.4, copper 0.3 ("varies by sensor type").

### [ifm K-plus page](https://www.ifm.com/gb/en/shared/technologies/kplus/one-sensing-range-for-all-metals) (maker)
- Standard inductive correction factors: steel 1, stainless 0.7, brass 0.5, aluminium 0.4, copper 0.3. "Sensing range calculation = correction factor * nominal sensing range."
- Disagrees with P+F on stainless (0.7 vs 0.85) and brass (0.5 vs 0.4); agrees on aluminium 0.4.

### LJ12A3-4-Z/BX (generic, no maker datasheet located)
- [Phipps Electronics](https://phippselectronics.com/support/lj12a3-4-proximity-sensor-series) (reseller): M12x1x60, Sn 4 mm, setting distance 0–3.2 mm, standard target mild steel 12 x 12 x 1, 6–36 VDC, 300 mA max, 500 Hz; non-magnetic metals reduce distance.
- [PiShop](https://www.pishop.us/product/inductive-proximity-sensor-switch-lj12a3-4-zbx/) (reseller): length 64, 6–36 VDC, 300 mA, 4 mm (the same page's features say "8mm"; internal conflict).
- [Iduino/Conrad sheet](https://asset.conrad.com/media10/add/160267/c1/-/en/002380072DS00/datablad-2380072-iduino-sensor-modul-passar-till-arduino-bulk.pdf) (reseller sheet): M12 x 60, 4 mm, 6–36 VDC, NPN, 300 mA; shell nickel-plated brass.
- Length conflict: 60 (Phipps, Iduino) vs 64 (PiShop). Repeat accuracy and hysteresis unpublished for this part.

### LJ18A3-8-Z/BX
- [Phipps](https://www.phippselectronics.com/support/lj18a3-8-proximity-sensor-series/) (reseller): M18, 8 mm ±10 %, 6–36 VDC, ≤300 mA, 0.5 kHz, hysteresis 10 % Sn, repeat ≤0.01 mm. The page labels Z/BX "normally closed"; the shop listings and the LJ12 page treat BX as NPN NO. Conflict.

### Omron E2E-X4MD1 (M8), [maker PDF](https://www.fa.omron.co.jp/product/item/E2E-X4MD1_5M/en/pdf/)
- M8, unshielded, Sn 4 ±10 %, set distance 0–3.2, differential travel 15 % max, standard target iron 20 x 20 x 1, 10–30 VDC, DC 2-wire NO, leakage 0.8 mA, residual 3 V at 100 mA, 1 kHz. "Sensitivity lowers with non-ferrous metals." Surrounding-metal clearance 9 (flush) / 12 (embedded) min; mutual interference 80 / 60 min.
- Note: a 2-wire sensor's 0.8 mA leakage and 3 V residual need an input that tolerates both; derived caution for a pulled-up MCU input.

### Omron E2EQ, [maker spec page](https://www.ia.omron.com/products/family/452/specification.html)
- X4X1/X8X1/X15X1 (long range): Sn 4/8/15 ±10 %, set 0–3.2/0–6.4/0–12, targets iron 12/18/30 sq x 1, 1 kHz/0.5 kHz/0.25 kHz, 10–30 VDC, 3–100 mA. X15X1 differential 15 % max.
- X3D1/X7D1/X10D1: Sn 3/7/10, set 0–2.4/0–5.6/0–8. "The sensing distance decreases with non-ferrous metal."
- Set distance = 0.8 Sn in every Omron row (derived: 3.2/4, 6.4/8, 12/15, 2.4/3, 5.6/7, 8/10).

### Shapeoko practice, [Carbide 3D troubleshooting homing](https://carbide3d.com/hub/docs/troubleshooting-homing) (maker)
- Inductive homing switches on Shapeoko/Nomad; "trigger with either steel or aluminum metal targets". LED lights on metal. Failures: chips on the face, missing/misaligned target, ESD from an ungrounded vacuum, pulled wires. Shapeoko 5 Pro squares Y with a switch per side, up to about 25 mm of error. No gap or sensor model given.

## 3. Optical slot sensors

### Omron EE-SX670..674, [datasheet via Farnell](https://www.farnell.com/datasheets/1830797.pdf) (maker PDF hosted by distributor)
- Slot 5 mm; through-beam IR 940 nm; min opaque object 2 x 0.8; differential distance 0.025 mm; 5–24 VDC ±10 %; NPN open collector 100 mA, 0.8 V residual; PNP 50 mA; 1 kHz min (3 kHz avg); EE-1001 4-pole connector; -25 to +55 °C; IP50.
- Repeat position: graph reference data only, Δd from 0.002 to 0.04 mm over 20 repetitions at 12 V. Not a spec.
- Mounting: two 3.2 dia holes (pitch not legible in extraction).
- [Farnell EE-SX670 page](https://uk.farnell.com/omron/ee-sx670/photo-interrupter-through-beam/dp/2293477) (reseller) confirms 5 mm slot, 5–24 VDC, 100 mA, 1 kHz.

### Vishay TCST2103, [maker PDF](https://wwwlegacy.vishay.com/docs/81147/tcst2103.pdf)
- Gap 3.1 mm; aperture 1 mm (TCST2202 0.5, TCST2300 0.25); resolution (ICrel 10–90 %) 0.6 mm (0.4, 0.2); body 24.5 x 6.3 x 10.8; IF max 60 mA; VCEO 70 V; phototransistor. Mounting hole not given ("with mounting flange").
- [RepRap Mechanical Endstop](https://reprap.org/wiki/Mechanical_Endstop) names TCST2103 as the opto alternative on hobby endstops.

## 4. Firmware and controller practice

### Grbl 1.1 (gnea/grbl, commit bfb67f0, 2021-01-22, cloned)
- [defaults.h](https://github.com/gnea/grbl/blob/bfb67f0c7963fe3ce4aaf8a97f9009ea5a8db36e/grbl/defaults.h): DEFAULT_HOMING_PULLOFF 1.0 mm in most machine profiles, 3.0 mm in one; feed 25–100 mm/min, seek 250–635 mm/min, debounce 250 ms.
- [limits.c](https://github.com/gnea/grbl/blob/bfb67f0c7963fe3ce4aaf8a97f9009ea5a8db36e/grbl/limits.c): HOMING_AXIS_SEARCH_SCALAR 1.5 ("Must be > 1 to ensure limit switch will be engaged"); HOMING_AXIS_LOCATE_SCALAR 5.0 ("Must be > 1 to ensure limit switch is cleared"). After homing the position is set to -pulloff (or max_travel + pulloff when homing to the other end).
- [config.h](https://github.com/gnea/grbl/blob/bfb67f0c7963fe3ce4aaf8a97f9009ea5a8db36e/grbl/config.h): the commented override example shows LOCATE_SCALAR 10.0 (conflicts with limits.c's 5.0 default; the comment is an example). ENABLE_SOFTWARE_DEBOUNCE re-checks after about 32 ms; recommends shielded cables grounded and a low-pass circuit on each limit pin. HARD_LIMIT_FORCE_STATE_CHECK off by default because bouncing switches can make the state check misread.
- [Grbl v1.1 configuration wiki](https://github.com/gnea/grbl/wiki/Grbl-v1.1-Configuration): $21 hard limits: "wire in a normally-open switch with the pin and ground"; two switches per axis "in parallel with the pin and ground"; "When the switch triggers, it will immediately halt all motion"; steppers "will have likely have lost steps", alarm until reset. $27 pull-off: "Make sure this value is large enough to clear the limit switch." $26 debounce 5–25 ms usually fine. $130–132 max travel end to end; used with soft limits and homing. $23: by default switches are in the positive direction.
- [Set-up the Homing Cycle](https://github.com/gnea/grbl/wiki/Set-up-the-Homing-Cycle): $27 "high enough so the limit switch is cleared, even when the feed phase overshoots"; max travel "slightly below the length of your axes"; gives up after 1.5x max travel; X- and X+ share one pin.
- [Wiring Limit Switches](https://github.com/gnea/grbl/wiki/Wiring-Limit-Switches): "Use NC switches"; NC in series, broken wire detected; NO in parallel, broken wire undetected and "the machine crashes"; internal pull-up about 47 k; add 1–4.7 k pull-ups to 5 V and 100 nF to GND near the board; twisted pair; optocouplers.
- [Grbl FAQ](https://github.com/gnea/grbl/wiki/Frequently-Asked-Questions): machine space all negative after homing; hard limit triggers on any pin change; noise skips to pull-off.

### FluidNC (bdring/FluidNC, commit 6735500, 2026-10-21, sparse clone)
- [Homing.h](https://github.com/bdring/FluidNC/blob/6735500abb71be33c09a3f202d66ad5fc9499063/FluidNC/src/Machine/Homing.h): feed_mm_per_min 50, seek_mm_per_min 200, settle_ms 250, seek_scaler 1.1 (x max_travel), feed_scaler 1.1 (x pulloff), positive_direction true, mpos_mm 0.
- [Motor.h](https://github.com/bdring/FluidNC/blob/6735500abb71be33c09a3f202d66ad5fc9499063/FluidNC/src/Machine/Motor.h): pulloff_mm 1.0 per motor; hard_limits false.
- [Axis.h](https://github.com/bdring/FluidNC/blob/6735500abb71be33c09a3f202d66ad5fc9499063/FluidNC/src/Machine/Axis.h): max_travel_mm 1000, soft_limits false.

### LinuxCNC, [homing configuration](https://linuxcnc.org/docs/html/config/ini-homing.html)
- "Soft(ware) limits are inside the limit switch area." "The soft limits automatically decelerate and stop the axes before they hit the limits switches." "Note that there is distance between the limit switches and actual physical hard contact." Home switch may be inside or outside soft limits. Search velocity too high can "overshoot enough to hit a limit switch or crash into the end of travel." Shared min-limit/home switch example.

### MKS DLC32 (makerbase-mks/MKS-DLC32, cloned)
- [Wiring manual](https://github.com/makerbase-mks/MKS-DLC32/blob/main/MKS-DLC32-main/doc/DLC32%20wiring%20manual.pdf) §IX: "the limit interface of the motherboard have X/Y/Z, the input signal voltage is 5V, the signal is -S. The mechanical switch only needs GND and S, the photoelectric switch needs power supply, this interface is 5v power supply". §X probe: 5 V signal, 5 V supply pin.
- [V2.1_003 PIN.pdf](https://github.com/makerbase-mks/MKS-DLC32/blob/main/MKS-DLC32-main/hardware/MKS%20DLC32%20V2.1_003/MKS%20DLC32%20V2.1_003%20PIN.pdf) (rendered and read): headers X-, Y-, Z-, Probe, each 3-pin 5V/GND/IO; X- IO36, Y- IO35, Z- IO34, Probe IO22. Motor sockets X, Y1, Y2, Z: two Y motors, one Y- input.
- [V2.1_003 SCH.pdf](https://github.com/makerbase-mks/MKS-DLC32/blob/main/MKS-DLC32-main/hardware/MKS%20DLC32%20V2.1_003/MKS%20DLC32%20V2.1_003%20SCH.pdf) sheet 6 ENDSTOP (rendered): connectors J9–J12, 3-pin (+5V, GND, signal); each axis signal goes through a series resistor (R21–R23) to a node pulled up to +3V3 (R18–R20) with a capacitor to GND (C17–C19). Probe adds clamp diodes to 3V3 and GND. Labels "X-(X-DIAG)" etc. Resistor and capacitor values not legible as text (vector, no text layer). Connector family (JST XH or other) not stated in the pages read.
- Conflict: manual says 5 V signal; schematic pulls the MCU node to 3.3 V through a series resistor. Reading: 5 V is the supply offered on the header, the MCU sees a 3.3 V-pulled, RC-filtered node.

## 5. Actuator travel, overtravel and setting

- [Panasonic term explanations](https://industry.panasonic.com/global/en/products/control/switch/micro/explain_term) (maker): FP, OP, RP, TTP, PT, OT ("permitted to travel after actuation without any damage"), MD, TT definitions; press "70% to 100% of the specified stroke"; plunger or lever pressed to "70% or more of OT"; a stroke set too close to OP gives unstable contact and inertia damage.
- [Omron (Aratas) FAQ FAQE20046](https://www.aratas.com/us-en/faq/switches/FAQE20046) (redirect from components.omron.com): stopping near OP or RP causes chattering; "Set the switch pushing distance from 60% to 90% of the specified overtravel (OT) value"; "Beyond 90%, the actuator or switch may be damaged."
- [Omron (Aratas) FAQ FAQE20006](https://www.aratas.com/us-en/faq/switches/FAQE20006): "Stroke = (FP-OP) + OT" for lever actuators; longer lever, longer stroke, lower OF.
- [Omron industrial limit-switch precautions](https://www.ia.omron.com/product/cautions/31/precautions_for_correct_use.html) (maker, for enclosed limit switches): press to "80% to 100% of the OT (i.e., 60% to 80% of the TT)"; optimum stroke "PT + {Rated OT × (0.7 to 1.0)}"; full stroke at TTP damages via dog inertia; "Make sure that the actuator does not exceed the OT"; dog angle 30° max 0.4 m/s, 45° 0.25 m/s, 60° 0.1 m/s, 60–90° 0.05 m/s; dog surface 6.3 S, about HV450; roller dog must meet the actuator at a right angle; standard dog 30–45° up to 0.5 m/s.
- Three makers' setting windows disagree: 70–100 % OT (Panasonic), 60–90 % OT (Omron/Aratas basic switches), 80–100 % OT (Omron industrial limit switches).
- No maker gives a mounting-position tolerance beyond drawing tolerances (Omron "±0.4 mm" general tolerance; mounting hole pitch ±0.1).

## 6. Router numbers used for the arithmetic (repo, not a source)

- [examples/router/parts/router.py](../../../../../examples/router/parts/router.py) intake: 300 x 300 x 80 travel; rapids 100 mm/s at 1000 mm/s² on X and Y, 20 mm/s at 500 mm/s² on Z; SFU1204 4 mm lead; MKS DLC32 board.
- Derived stopping distances v²/(2a): X/Y rapid 100²/2000 = 5.0 mm; Z rapid 20²/1000 = 0.4 mm. Grbl default seek 500 mm/min (8.33 mm/s) at 1000 mm/s²: 0.035 mm; FluidNC default seek 200 mm/min (3.33 mm/s): 0.006 mm.
- Derived proximity windows: LJ12A3-4 on aluminium, 4 x 0.4 = 1.6 mm nominal, Sa 0.81 x 1.6 = 1.3 mm; LJ18A3-8, 3.2 / 2.6 mm. Hysteresis bound 0.2 Sr; for 1.6 mm, 0.32 mm.
