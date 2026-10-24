# Overtravel and trip tolerance, not the switch type, decide whether an end switch trips safely

aicad should model a limit or homing switch as a catalogue row with three parts. The first is **a trip point with its tolerance**: the operating position OP ± t for a lever switch, or the rated distance Sn and its assured fraction for a proximity sensor. The second is **the travel the switch tolerates past the trip**: the minimum overtravel OT for a lever, unlimited for a proximity sensor or slot sensor whose target passes by. The third is **the release band**: the movement differential MD for a lever, the hysteresis H for a proximity sensor. The body and its holes come after these. The makers publish all of them. Omron's SS-5GL lever trips at **8.8 ± 0.8 mm** and tolerates only **1.0 mm** of overtravel. The D2F-L trips at **6.8 ± 1.5 mm** with **0.55 mm** of OT, and the sealed D2HW long hinge lever trips at **13.3 ± 0.8 mm** with **2.5 mm** of OT ([Omron SS](https://omronfs.omron.com/en_US/ecb/products/pdf/en-ss.pdf), [Omron D2F](https://omronfs.omron.com/en_US/ecb/products/pdf/en-d2f.pdf), [Omron D2HW](https://omronfs.omron.com/en_US/ecb/products/pdf/en-d2hw.pdf)). On most of these levers the trip tolerance is as large as the overtravel or larger. A switch on fixed holes, struck head-on by a carriage that is stopped by a hard stop, therefore cannot be guaranteed both to trip before the stop and to survive the stop. The geometry has three ways out: a slotted mount adjusted on assembly, a long-OT lever, or actuation by a dog that slides past the lever. The router's own numbers make the point sharper. Its X and Y rapids (100 mm/s at 1000 mm/s²) need **5.0 mm** to stop (derived, v²/2a), two to twenty times any lever's OT. A head-on lever is therefore only safe as a homing switch at seek speed (0.035 mm to stop at grbl's default 500 mm/min), behind soft limits, on a mount that is adjusted or precisely machined. A hard limit that must stop a rapid needs a dog with at least 5 mm of dwell, or a proximity sensor. Inductive sensors move the problem to a gap window. The generic LJ12A3-4-Z/BX is rated **4 mm on steel**. Both makers that publish factors put aluminium at **0.4** ([ifm](https://www.ifm.com/gb/en/shared/technologies/kplus/one-sensing-range-for-all-metals), [Pepperl+Fuchs](https://pepperl-fuchs.com/usa/en/39764.htm)), so over the router's 6061 the assured gap is about **1.3 mm** (derived). Firmware sets the last two numbers. grbl and FluidNC both default to a **1.0 mm pull-off**, which is less than the release travel of several lever switches (MD up to 2.8 mm), so a check must compare pull-off with MD. The MKS DLC32 has **three limit inputs (X−, Y−, Z−)**, 3-pin headers wired 5 V/GND/signal, with the signal pulled up to 3.3 V through an RC filter. It cannot give each side of a two-motor Y its own switch, and its 5 V header cannot power a 6–36 V inductive sensor. Raw extracts are in the [notes](../research_notes/Electrical%20parts/switches.md).

## A lever switch row is a trip window, an overtravel and a release band

Omron's tables give every travel figure a catalogue row needs. The PDFs were read through a text fetch, so the drawing dimensions came through unlabelled. Where the table gives a body outline, the values are the drawing callouts or a reseller's figure, and the table says which.

| Switch (actuator) | OF max | OP | OT min | MD max | FP max | Body, holes | Rating | Mech. life | Source |
|---|---|---|---|---|---|---|---|---|---|
| Omron SS-5GL (hinge lever) | 0.49 N | 8.8 ± 0.8 | 1.0 | 1.0 | 13.6 | 19.8 × 6.4 callouts; 2.35 holes at 9.5 ± 0.1; M2.3 at 0.23–0.26 N·m | 5 A 125 VAC, 3 A 250 VAC; no DC rating (SS-5F: 5 A 30 VDC) | 30 M | [Omron SS](https://omronfs.omron.com/en_US/ecb/products/pdf/en-ss.pdf) |
| Omron SS-5GL13 (simulated roller) | 0.49 N | 10.7 ± 0.8 | 1.0 | 1.0 | 15.5 | as above | as above | 30 M | same |
| Omron SS-5GL2 (hinge roller) | 0.49 N | 14.5 ± 0.8 | 1.0 | 1.0 | 19.3 | as above; roller 4.8 × 3.2 | as above | 30 M | same |
| Omron SS-5GL111 (long hinge) | 0.39 N | (garbled) | 1.2 | 1.2 | 16.8 | as above | as above | 30 M | same |
| Omron D2F (pin plunger) | 1.47 N | 5.5 ± 0.3 | 0.25 | 0.12 | — | 12.8 × 5.8 × 6 (height from [TME](https://www.tme.eu/lu/en/details/d2f-l/microswitches-snap-action/omron-electronic-components/), reseller); M2 at 0.08–0.1 N·m | 3 A 125 VAC, 2 A 30 VDC | 1 M | [Omron D2F](https://omronfs.omron.com/en_US/ecb/products/pdf/en-d2f.pdf) |
| Omron D2F-L (hinge lever) | 0.78 N | 6.8 ± 1.5 | 0.55 | 0.5 | 10 | as above | as above | 1 M | same |
| Omron D2F-L2 (hinge roller) | 0.78 N | 13 ± 2 | 0.55 | 0.5 | 16.5 | as above | as above | 1 M | same |
| Omron D2F-L3 (simulated roller) | 0.78 N | 8.5 ± 1.2 | 0.5 | 0.45 | 13 | as above | as above | 1 M | same |
| Omron V-15-1C25 (pin plunger) | 1.96 N | 14.7 ± 0.4 | 1.0 | 0.4 | — | 27.8, 10.3, 15.9 callouts; 3.1 holes at 22.2 ± 0.1; M3 at 0.39–0.59 N·m | 15 A 250 VAC; 0.6 A 125 VDC; no 30 VDC row | 50 M | [Omron V](https://omronfs.omron.com/en_US/ecb/products/pdf/en-v.pdf) |
| Omron V-155-1C25 (short hinge roller) | 2.35 N | 20.7 ± 0.6 | 0.8 | 0.6 | — (PT 1.6) | as above; lever 34 ± 0.8 | as above | 50 M | same |
| Omron V-156-1C25 (hinge roller) | 1.23 N | 20.7 ± 1.2 | 1.6 | 1.5 | — (PT 4.0) | as above | as above | 50 M | same |
| Omron V-153-1C25 (long hinge) | 0.69 N | 15.2 +2.6/−3.2 | 2.0 | 2.8 | — (PT 9.0) | as above; lever 59.4 ± 0.8 | as above | 50 M | same |
| Omron D2HW (hinge lever, no posts) | 0.75 N | 11.5 ± 0.5 | 1.6 | 0.5 | 12.8 | 2.4 posts or M3 tap; IP67 | 2 A 12 VDC, 1 A 24 VDC, 0.1 A 125 VAC | 1 M | [Omron D2HW](https://omronfs.omron.com/en_US/ecb/products/pdf/en-d2hw.pdf) |
| Omron D2HW (long hinge, no posts) | 0.5 N | 13.3 ± 0.8 | 2.5 | 0.8 | 15.5 | as above; lever 20 ± 0.3 | as above | 1 M | same |
| Omron D2HW (simulated roller, no posts) | 0.65 N | 15.2 ± 0.5 | 1.9 | 0.5 | 16.5 | as above | as above | 1 M | same |
| Generic KW12-3 / KW11-3Z | — | — | — | — | — | 20 × 10 × 6; KW11-3Z "lip 14mm" | 5 A (250 VAC) | — | [solde.red KW12-3](https://www.mouser.com/catalog/specsheets/Soldered_101411%20microswitch%20kw12%203.pdf), [domoticx KW11-3Z](https://domoticx.net/webshop/microswitch-3-polig-5a-250vac-met-lip-14mm-10t85-kw11-3z-2) (resellers) |

Positions are measured from the mounting-hole centre, as Omron's drawings give them. Pretravel on a lever model is FP − OP: Omron tables it only for the V series, and its FAQ gives a lever's whole stroke as "(FP-OP) + OT" ([Omron/Aratas FAQ E20006](https://www.aratas.com/us-en/faq/switches/FAQE20006)). Every Omron drawing carries a general tolerance of ±0.4 mm ([Omron SS](https://omronfs.omron.com/en_US/ecb/products/pdf/en-ss.pdf)), and no maker states a separate mounting-position tolerance. No maker publishes repeatability for these switches. The KW12 and KW11 parts on hobby endstop boards have no maker datasheet that I could find: resellers give only the outline and 5 A. Their trip window is unknown, and a row for them should say so instead of borrowing Omron's. ZF's DC-series URL served a different page, so the DC series is not sourced. Three things in the table matter for desktop use. **SS-5 has no DC rating** (only SS-5F does). **D2HW is the only sealed (IP67) row**, which matters under router chips. And D2HW's long hinge combines a ±0.8 mm trip with 2.5 mm of OT, the best ratio of overtravel to tolerance in the table.

## Proximity and slot sensors trade overtravel for a gap window

| Sensor | Body | Sn / slot | Assured / set | H | Repeat | Supply, output | Source |
|---|---|---|---|---|---|---|---|
| LJ12A3-4-Z/BX | M12×1, 60 long (PiShop: 64) | 4 mm, steel 12×12×1 | 0–3.2 | not published | not published | 6–36 VDC, NPN NO, 300 mA, 500 Hz | [Phipps](https://phippselectronics.com/support/lj12a3-4-proximity-sensor-series), [PiShop](https://www.pishop.us/product/inductive-proximity-sensor-switch-lj12a3-4-zbx/), [Iduino sheet](https://asset.conrad.com/media10/add/160267/c1/-/en/002380072DS00/datablad-2380072-iduino-sensor-modul-passar-till-arduino-bulk.pdf) (resellers) |
| LJ18A3-8-Z/BX | M18 | 8 mm ± 10 % | — | 10 % Sn | ≤ 0.01 mm | 6–36 VDC, ≤ 300 mA, 0.5 kHz | [Phipps](https://www.phippselectronics.com/support/lj18a3-8-proximity-sensor-series/) (reseller) |
| Omron E2E-X4MD1 | M8, unshielded | 4 mm ± 10 %, iron 20×20×1 | 0–3.2 | ≤ 15 % | — | 10–30 VDC, 2-wire NO, 0.8 mA leakage, 3 V residual, 1 kHz | [Omron E2E-X4MD1](https://www.fa.omron.co.jp/product/item/E2E-X4MD1_5M/en/pdf/) |
| Omron E2EQ-X4X1 / X8X1 | M12 / M18 class | 4 / 8 mm ± 10 % | 0–3.2 / 0–6.4 | — | — | 10–30 VDC, 3–100 mA, 1 / 0.5 kHz | [Omron E2EQ](https://www.ia.omron.com/products/family/452/specification.html) |
| Omron EE-SX670 (slot) | 2 × 3.2 holes | 5 mm slot; object ≥ 2 × 0.8 | — | 0.025 mm | graph only: 0.002–0.04 mm | 5–24 VDC, NPN 100 mA, 1 kHz, EE-1001 plug, IP50 | [Omron EE-SX67](https://www.farnell.com/datasheets/1830797.pdf) |
| Vishay TCST2103 (slot) | 24.5 × 6.3 × 10.8 | 3.1 mm gap, 1 mm aperture | — | — | resolution 0.6 mm | phototransistor, IF ≤ 60 mA | [Vishay TCST2103](https://wwwlegacy.vishay.com/docs/81147/tcst2103.pdf) |

The standard behind the rows is EN/IEC 60947-5-2. Pepperl+Fuchs gives the bounds: **0 < Sa ≤ 0.81·Sn, hysteresis ≤ 0.2·Sr and repeat accuracy ≤ 0.1·Sr**, with Sr held within ±10 % of Sn. The standard target is a 1 mm FE 360 steel square whose side is 3·Sn or the face diameter, whichever is larger ([Pepperl+Fuchs](https://pepperl-fuchs.com/usa/en/39764.htm)). Omron's set distances follow the same rule: every E2E and E2EQ row sets at 0.8·Sn (derived). A row for a no-name LJ part can take the IEC bounds where its seller publishes nothing. Material is the largest correction. Both makers give **aluminium 0.4** and copper 0.3, but they differ on stainless (ifm 0.7, P+F 0.85) and brass (ifm 0.5, P+F 0.4) ([ifm](https://www.ifm.com/gb/en/shared/technologies/kplus/one-sensing-range-for-all-metals), [Pepperl+Fuchs](https://pepperl-fuchs.com/usa/en/39764.htm)). Carbide 3D's Shapeoko homes on inductive switches that "trigger with either steel or aluminum metal targets", and it lists chips on the face, missing targets and ESD from an ungrounded vacuum as the usual failures ([Carbide 3D](https://carbide3d.com/hub/docs/troubleshooting-homing)). Omron's M8 sensor also needs **9 mm of clear metal-free space around a flush mount** ([Omron E2E-X4MD1](https://www.fa.omron.co.jp/product/item/E2E-X4MD1_5M/en/pdf/)), which is a geometric check aicad can run. For the slot sensors, a flag passes through the slot, so overtravel is limited only by the flag's length. EE-SX670's 0.025 mm differential is the tightest release band in this report.

## Firmware puts the trip between the soft end and the hard stop

| Topic | grbl 1.1 | FluidNC | LinuxCNC / others |
|---|---|---|---|
| Pull-off default | `DEFAULT_HOMING_PULLOFF 1.0` mm (3.0 in one profile) ([defaults.h](https://github.com/gnea/grbl/blob/bfb67f0c7963fe3ce4aaf8a97f9009ea5a8db36e/grbl/defaults.h)); must be "high enough so the limit switch is cleared, even when the feed phase overshoots" ([homing wiki](https://github.com/gnea/grbl/wiki/Set-up-the-Homing-Cycle)) | `pulloff_mm` 1.0 per motor ([Motor.h](https://github.com/bdring/FluidNC/blob/6735500abb71be33c09a3f202d66ad5fc9499063/FluidNC/src/Machine/Motor.h)) | — |
| Seek / feed | 500 / 25 mm/min typical; search 1.5 × max travel, re-locate 5 × pull-off ([limits.c](https://github.com/gnea/grbl/blob/bfb67f0c7963fe3ce4aaf8a97f9009ea5a8db36e/grbl/limits.c)) | 200 / 50 mm/min; 1.1 × max travel, 1.1 × pull-off ([Homing.h](https://github.com/bdring/FluidNC/blob/6735500abb71be33c09a3f202d66ad5fc9499063/FluidNC/src/Machine/Homing.h)) | search too fast "might overshoot enough to hit a limit switch or crash into the end of travel" ([LinuxCNC](https://linuxcnc.org/docs/html/config/ini-homing.html)) |
| Where things sit | max travel "slightly below the length of your axes"; home position = −pull-off, all machine space negative ([wiki](https://github.com/gnea/grbl/wiki/Set-up-the-Homing-Cycle), [FAQ](https://github.com/gnea/grbl/wiki/Frequently-Asked-Questions)) | `mpos_mm` assigned after pull-off | "Soft(ware) limits are inside the limit switch area"; "there is distance between the limit switches and actual physical hard contact" ([LinuxCNC](https://linuxcnc.org/docs/html/config/ini-homing.html)) |
| Hard limits | any pin change "will immediately halt all motion"; steppers "will have likely have lost steps"; both ends' switches on one pin ([config wiki](https://github.com/gnea/grbl/wiki/Grbl-v1.1-Configuration)) | `hard_limits` false by default | soft limits "decelerate and stop the axes before they hit the limits switches" |
| NO / NC, noise | "Use NC switches": a broken NC wire is caught, a failed NO switch lets "the machine crash"; 1–4.7 kΩ pull-up, 100 nF to GND, twisted pair ([wiring wiki](https://github.com/gnea/grbl/wiki/Wiring-Limit-Switches)); shielded cable and an RC low-pass per pin ([config.h](https://github.com/gnea/grbl/blob/bfb67f0c7963fe3ce4aaf8a97f9009ea5a8db36e/grbl/config.h)) | — | RepRap: design so an unplugged switch "registers as 'at the end'" ([RepRap](https://reprap.org/wiki/Mechanical_Endstop)) |

The MKS DLC32 V2.1 board fixes the router's wiring options. Its pin sheet shows **three limit headers, X− (IO36), Y− (IO35) and Z− (IO34)**, plus a Probe header (IO22). Each header has three pins: 5 V, GND and signal. The board also has motor sockets X, Y1, Y2 and Z ([DLC32 PIN V2.1_003](https://github.com/makerbase-mks/MKS-DLC32/blob/main/MKS-DLC32-main/hardware/MKS%20DLC32%20V2.1_003/MKS%20DLC32%20V2.1_003%20PIN.pdf)). On the schematic's ENDSTOP sheet, each signal passes through a series resistor to a node pulled up to **+3V3**, with a capacitor to ground ([DLC32 SCH sheet 6](https://github.com/makerbase-mks/MKS-DLC32/blob/main/MKS-DLC32-main/hardware/MKS%20DLC32%20V2.1_003/MKS%20DLC32%20V2.1_003%20SCH.pdf)). The wiring manual calls the input "5V". It also says a mechanical switch "only needs GND and S", and that the 5 V pin powers an optical switch ([DLC32 wiring manual §IX](https://github.com/makerbase-mks/MKS-DLC32/blob/main/MKS-DLC32-main/doc/DLC32%20wiring%20manual.pdf)). Three consequences follow (derived):
- The board has one input per axis, so a second end needs a series NC pair on the same pin, and a two-motor Y cannot square itself against a switch per side on this board's headers.
- An LJ12A3 (6–36 V) cannot run from the header's 5 V; it needs a 12/24 V feed, with its NPN output pulling the 3.3 V node to ground.
- A 2-wire sensor such as the E2E-X4MD1 leaves up to 3 V across itself when on, which a 3.3 V-pulled input would read as high.

The pages I read do not name the connector family (JST XH or otherwise), and the resistor and capacitor values are not legible.

## The check: four inequalities per switch

Take the axis coordinate s positive toward the switch. Let s_end be the last position the controller may command (the soft end), s_hs the position where the carriage meets the hard stop, and s_OP the nominal trip point once mounted. The trip tolerance t is the catalogue OP tolerance, or 0.1·Sr plus the gap error for a proximity sensor, plus the host's hole-position tolerance (Omron's ±0.4 general tolerance where nothing better exists). d = v²/(2a) is the stopping distance at the fastest speed that can reach the switch, and p is the pull-off.

1. **No false trip inside travel:** s_OP − t ≥ s_end. With grbl's convention the home sits p inside the trip point, so this reads p ≥ 0 plus the margin that rule 4 sets.
2. **Trips in time:** s_OP + t + d ≤ s_hs. The switch must trip early enough for the axis to stop before the hard stop.
3. **Lever not over-driven:** s_hs − (s_OP − t) ≤ k·OT_min. Omron's basic-switch FAQ sets k = 0.9 ("Beyond 90%, the actuator or switch may be damaged", [Omron/Aratas FAQ E20046](https://www.aratas.com/us-en/faq/switches/FAQE20046)). This rule applies only when the carriage drives the lever head-on. A dog that slides past the lever replaces it with a dwell check: the dog's flat must be at least t + d long, and the dog's angle limits the speed. Omron's industrial guidance allows **30° at 0.4 m/s, 45° at 0.25 m/s and 60° at 0.1 m/s** ([Omron precautions](https://www.ia.omron.com/product/cautions/31/precautions_for_correct_use.html)). A proximity sensor or slot sensor has no rule 3, only the gap window g ≤ k_mat·0.81·Sn.
4. **Pull-off clears the release band:** p > MD_max (lever) or p > 0.2·Sr (proximity), plus overshoot at the feed rate.

Combining 2 and 3 gives the feasibility test for a head-on lever: **k·OT − 2t ≥ d**. The router's numbers ([router.py](../../../../examples/router/parts/router.py) intake: rapids 100 mm/s at 1000 mm/s² on X and Y, 20 mm/s at 500 mm/s² on Z) give these results, all derived:

| Case | d | SS-5GL (OT 1.0, t 0.8+0.4) | D2F-L (0.55, 1.5+0.4) | D2HW long hinge (2.5, 0.8+0.4) |
|---|---|---|---|---|
| X/Y rapid into the switch | 5.0 mm | fails | fails | fails |
| Z rapid | 0.4 mm | fails (0.9 − 2.4 < 0.4) | fails | fails at ±0.4 holes (2.25 − 2.4); passes with machined holes, t ≈ 0.8 (0.65) |
| Homing seek, grbl 500 mm/min | 0.035 mm | fails at ±0.4 holes; passes only if set at assembly (t → 0) | passes only if set at assembly | passes with machined holes (0.65) |

Holes at Omron's ±0.4 general tolerance cannot locate any of these levers inside its own overtravel. Every head-on design therefore needs one of three things: a slotted mount set at assembly (so t falls to the setter's skill), soft limits so that only the homing seek ever reaches the switch, or a sliding dog or non-contact sensor. Rule 4 also catches a firmware default: a 1.0 mm pull-off does not clear V-156 (MD 1.5) or V-153 (MD 2.8), and only equals SS-5GL's 1.0. For setting a switch that is held operated, the makers disagree on the depth: 70–100 % of OT ([Panasonic](https://industry.panasonic.com/global/en/products/control/switch/micro/explain_term)), 60–90 % ([Omron/Aratas FAQ](https://www.aratas.com/us-en/faq/switches/FAQE20046)) and 80–100 % for enclosed limit switches ([Omron precautions](https://www.ia.omron.com/product/cautions/31/precautions_for_correct_use.html)). For a check, the safe intersection is **80–90 % of OT**. Omron also warns that a switch "constantly pressed" will fail quickly ([Omron precautions](https://www.ia.omron.com/product/cautions/31/precautions_for_correct_use.html)), so a design that parks the machine on its switch is a warning case.

## What a catalogue row and a check should hold

- **Row:** actuator kind; OP and its ± tolerance (or Sn, the material factor table and Sa = 0.81·Sn); OT_min; MD_max (or H); FP max; OF max; hole Ø, pitch and screw torque; rating split into AC and DC (rows without DC say so); IP rating; contact form (prefer NC); supply range for powered sensors; source and its tier.
- **Check:** the four rules above for each switch, plus the board fit: input count per axis, header voltage against sensor supply, residual voltage against the pull-up level, and the clearance around a flush inductive face.
- **Stated, not derived:** the hard stop's position, s_end, the controller's v and a (the router already states them), and whether the mount is adjustable.

## Gaps and conflicts

- **Not sourced:**
  - a maker datasheet for KW11/KW12 and for the LJ series (their hysteresis and repeatability for LJ12A3 are unpublished);
  - ZF/Cherry DC tables;
  - Honeywell rows;
  - the DLC32's connector family and filter values;
  - SS and V body heights as labelled values;
  - any maker figure for a switch's repeatability;
  - any maker mounting-position tolerance;
  - FluidNC's wiki text (blocked), whose defaults come from its source instead.
- **Conflicts:**
  - Omron D2F-L operating force: the datasheet gives 0.78 N, TME 1.47 N (the pin plunger's value).
  - Overtravel setting: Panasonic, Omron's FAQ and Omron's industrial precautions give three different windows (70–100 %, 60–90 % and 80–100 %).
  - Material factors: ifm and P+F differ on stainless and brass.
  - LJ12A3 length: 60 or 64 mm, and PiShop's page says both 4 and 8 mm.
  - Phipps calls LJ18A3-8-Z/BX normally closed, while the other listings sell BX as NPN NO.
  - DLC32: the manual says 5 V inputs, the schematic pulls them to 3.3 V.
  - grbl's config.h example gives a locate scalar of 10.0, while limits.c's default is 5.0.
  - The Omron D2HW AC rating appears as both 125 VAC and 100 VAC in one datasheet.
