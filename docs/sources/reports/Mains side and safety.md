# Mains side and safety: a 10 A inlet, a T-fuse sized at 75 %, a contactor held in by its own NO contact, and an e-stop that cuts mains

The router's mains side can be built from catalogue parts whose ratings are all sourced. A **Schurter KD** inlet (C14, 5x20 fuseholder 1- or 2-pole, 2-pole rocker) is rated **10 A / 250 VAC** IEC and, on the current maker page, UL/CSA too. A **Littelfuse 218** time-lag fuse breaks **10x its rating at 250 VAC** (63 A for 6.3 A, 100 A for 10 A). Littelfuse says to load it to **no more than 75 %**. A **Schneider TeSys K LC1K0610** contactor has a **1 NO auxiliary** for the hold-in, a 20 A thermal rating, 6 A AC-3, a **30 VA inrush / 4.5 VA sealed** coil and a 45 x 58 x 57 mm body, in 230 V (P7) and 120 V (G7) coil versions. Harmony XB5 22 mm buttons carry **3 A AC-15 at 240 V, 6 A at 120 V, Ith 10 A**, and the e-stop's NC contacts are **positive opening per IEC 60947-5-1 Annex K**. IEC 60204-1 clause 8 gives the bonding rules: every exposed conductive part goes to the protective bonding circuit, a separate PE conductor is **2.5 mm² Cu when protected and 4 mm² when not**, there is no switch in the PE path, and PE is green-and-yellow. The MKS DLC32 has, by forum report, **no spare input** for feed hold or door, and its J5 is the ESP32 reset line. That is acceptable, because the sources agree the e-stop must cut power through electromechanical switchgear, not signal the controller. One finding matters for the model: **at 115 VAC the loads exceed the 10 A inlet** (derived, below), so the 115 V build needs a 15 A inlet or two feeds.

Labels: **maker** = maker's datasheet or a distributor copy of it; **standard** = quoted from a public excerpt or summary; **vendor** = reseller, forum or third-party summary; **derived** = arithmetic here. All quotes and URLs are in `research_notes/Mains side and safety/notes.md`.

## 1. Fused, switched C14 inlet

| Item | Schurter KD | Schurter DD11 | Source |
|---|---|---|---|
| IEC rating | 10 A / 250 VAC 50 Hz | 10 A / 250 VAC 50 Hz | [KD page](https://at.schurter.com/en/datasheet/KD), [DD11 page](https://at.schurter.com/en/datasheet/DD11) (maker) |
| UL/CSA rating | 10 A / 250 VAC 60 Hz (2017 copy: 10 A / **125** VAC) | 10 A / 250 VAC (older RS copy: **8 A**, 7 A with cover) | maker; [Farnell 2017](https://www.farnell.com/datasheets/2351262.pdf), [RS copy](https://docs.rs-online.com/dd66/0900766b81148d4e.pdf) |
| Fuse | 5x20 or 6.3x32; holder 1- or 2-pole, PC2 (IEC 60127-6) | 5x20; 1- or 2-pole | maker |
| Switch | rocker **2-pole** (IEC 61058-1); 1-pole on request | rocker 2-pole, plain or lit | maker |
| Panel | screw-on max 8 mm; snap-in 1.5 / 2 / 2.5 mm | screw-on max 8 mm; rear max 2 mm | maker |
| Mounting | screw (M3, ø3.2/3.6, ø6.3x90° csk) or snap-in; 0.5 N·m max | screw from front or back | maker |
| Terminals | QC **4.8 x 0.8 mm** tin-plated | QC 4.8 x 0.8 mm; drawing labels "PE N L" | maker |
| Other | class I (IEC 61140), front IP40, -25 to 70 °C, 4 kVAC L/N-PE | -25 to 85 °C, pin temp 70 °C at 10 A | maker |

**KD dimensions (inferred from unlabelled drawing numbers, [maker PDF](https://www.schurter.com/bundles/snceschurter/epim/_ProdPool_/newDS/en/typ_KD.pdf)):** the cut-out is **66.5 x 27.5 mm (+0.2/0)**, the only toleranced pair, and it is shared by both mountings. The screw-on flange is about **83.5** long with **75.5 mm** screw centres. The snap-in flange is about **69**, and 30 is a likely flange height. The depth behind the panel is **not read**: 55 is a candidate, but it is unconfirmed. The DD11's overall length is labelled **65**. Its cut-out is **not read**.

**Not read:** a 6.3 mm faston variant of either Schurter series, the Qualtek 719W/723W datasheets (DigiKey lists the 719W-00/03 as 10 A 250 V, twin-fused drawer, 4.8 mm QC, no switch), Delta and CUI. A PE terminal rating was not stated by any of them. Model the KD with **4.8 mm** tabs, so the receptacles are 4.8 mm (187 series), not 6.3 mm.

## 2. Fuse: Littelfuse 218 (5x20, time-lag, IEC 60127-2 sheet 3)

| In | Voltage | Breaking at 250 VAC | Source |
|---|---|---|---|
| 3.15 A | 250 V | unclear (35 A row; mapping not read) | [218 datasheet](https://littelfuse.com/%7E/media/electronics/datasheets/fuses/littelfuse_fuse_218_datasheet.pdf.pdf) (maker) |
| 4 A | 250 V | 40 A | maker |
| 5 A | 250 V | 50 A | maker |
| 6.3 A | 250 V | 63 A | maker |
| 8 A | 250 V | 80 A | maker |
| 10 A | 250 V | 100 A | maker |

The time-current points are 150 %: ≥ 60 min (≤ 6.3 A) or ≥ 30 min (8–16 A); 210 %: ≤ 120 s; 275 %: 0.6–10 s; 400 %: 0.15–3 s; **1000 %: 20 ms min, 300 ms max** (maker). [Fuseology](https://info.littelfuse.com/hubfs/Fuseology%20Design%20Guide.pdf) (maker guide) says: "operated at no more than **75 %** of the nominal current rating" at 25 °C, with ambient effects "in addition"; the pulse I²t should be ≤ **20 %** of the melting I²t; and IEC 60127-2 fuses must not open at 150 % of In.

**Sizing (derived).** At 230 VAC the loads are LRS-350-48 3.4 A typ (maker), plus the governor at 500 W / 230 V ≈ 2.2 A if the power factor is 1 (it is not sourced, so take more), plus the LRS-50-24 (not read, small). That comes to about **6 A**, and 6 / 0.75 = 8 A, so use a **T8A or T10A**. At 115 VAC the loads are 6.8 A, plus about 4.4 A for the governor, plus the LRS-50, which is about **11.5 A**. That is **over the 10 A inlet and the 10 A C13 cord**. The 115 V build needs a 15 A (C20 or NEMA) inlet, or the spindle on its own feed. The LRS-350's **60 A inrush** is a cold-start capacitor charge. A T6.3A fuse's 10x point is 63 A for at least 20 ms, so a 6.3 A fuse is marginal and 8–10 A is comfortable (derived; the pulse I²t is not read).

## 3. Emergency stop, 22 mm, Schneider Harmony XB5

| Item | XB5AS8445 (1NO+1NC) | ZBE102 add-on block | Source |
|---|---|---|---|
| AC-15 | 6 A at 120 V; 3 A at 240 V (A600) | same | [XB5AS8445](https://www.farnell.com/datasheets/2338567.pdf) (maker); [ZBE102](https://www.one-elec.com/en/single-contact-block-silver-alloy-screw-clamp-terminal-1-nc-zbe102.html) (reseller copy) |
| DC-13 | 0.55 A/125 V, 0.27 A/250 V, 0.1 A/600 V; "0.5 A at 24 V, DC-13" appears only in the durability data | same set | maker |
| Ith | 10 A | 10 A | maker |
| Positive opening | EN/IEC 60947-5-1 Annex K; EN/ISO 13850 | Annex K | maker |
| Hole / panel | 22 mm; clamping **1–6 mm** | — | maker |
| Head / depth | Ø40 red mushroom, turn to release; depth **82 mm** (reference point not stated) | — | maker |
| Wire | — | ≤ 2 x 1.5 mm² with ferrule | reseller copy |
| Durability | 300 000 cycles mechanical | — | maker |

For **two NC contacts**, use the **XB5AS8444**: Farnell's title reads "DPST-NC, 6A, 120VAC" ([Farnell](https://nl.farnell.com/schneider-electric/xb5as8444/emergency-stop-sw-dpst-nc-6a-120vac/dp/2780588), title only). The other way is an XB5AS8445 with its NO left free plus one ZBE102. An RS copy of a 40 mm XB5 e-stop sheet gives **22.5 mm** mounting, **73.2 mm** depth, ISO 13850 and IEC 60947-5-5, but it is internally inconsistent on its contacts ([RS](https://docs.rs-online.com/1d72/A700000015937932.pdf)). Model the hole as **22.3 mm** (the 22/22.5 spread is a sheet discrepancy), the panel as 1–6 mm and the depth as ≤ 82 mm. **Not read:** IDEC XW1E, Eaton M22-PV/K02, and a DC-13 rating at 24 V as such.

## 4. Contactor: Schneider TeSys K LC1K0610 (3P + 1 NO aux)

| Item | LC1K0610**P7** (230 VAC coil) | LC1K0610**G7** (120 VAC coil) | Source |
|---|---|---|---|
| AC-3 | 6 A ≤ 440 V; 1.5 kW at 220–230 V | 6 A (< 60 °C) ≤ 440 V; 1.5 kW at 220–230 V | [P7](https://www.farnell.com/datasheets/2334824.pdf), [G7](https://docs.rs-online.com/c7de/A700000013196362.pdf) (maker) |
| Thermal (free air) | 20 A at ≤ 50 °C | 20 A at 60 °C | maker |
| AC-1 | not listed | not listed | — |
| Coil | 30 VA inrush, 4.5 VA sealed (20 °C) | same | maker |
| Aux | **1 NO** (hold-in) | 1 NO | maker |
| W x H x D | **45 x 58 x 57 mm** | same | maker |
| Mounting | rail (35 mm DIN) or plate | same | maker |
| Wire | 1.5–4 mm² solid; 0.75–4 flexible; 0.34–2.5 with ferrule; 0.8–1.3 N·m, PH2 | same | maker |
| Durability | — | 10 M cycles mechanical | maker |

The load is two switch-mode supplies, which present a capacitive inrush, not a motor. The thermal 20 A covers about 6–12 A of running current (derived). No sheet gives an AC-1 or capacitive rating, so that is **not read**. The coil current through the e-stop and start contacts is 30 VA / 230 V = 0.13 A inrush and 4.5 / 230 = 0.02 A sealed (at 120 V: 0.25 A and 0.04 A, derived). That is well inside 3 A AC-15. A DIN-rail alternative is the **Finder 22.34.0.230.4720** (3NO+1NC, 25 A, 250 V, 2 VA silent coil, 35 x 84 x 60.8 mm, [mirror](https://www.radiolocman.com/datasheet/data.html?di=101494), maker data). **Not read:** Finder 22.32, ABB AF09/B6, LC1D09.

## 5. Start button: XB5AA31 (green flush, 1 NO)

It is rated 6 A at 120 V and 3 A at 240 V AC-15 (A600), with Ith 10 A, a 22 mm hole, **52 mm depth**, 30 mm width and 10 M cycles ([maker](https://iportal.se.com/Contents/docs/SQD-XB5AA31_DATA%20SHEET.PDF)). The clamping range is not on its page, but it takes the XB5 family's 1–6 mm (assumed from §3).

**The latching circuit.** L feeds the fuse, then the e-stop NC (and the second NC, in series), then the start NO in parallel with the contactor aux NO, then coil A1, with A2 to N. The contactor's main poles switch L and N to both supplies' L/N. A power cut drops the coil, and the aux opens, so the machine stays off until someone presses start. That is the no-volt release. It meets "the reset shall only prepare the machine to be put back in operation and not restart the machine" ([MCW](https://www.motorcontrolwarehouse.co.uk/media/pdf/E-Stop%20safety%20measures%20-%20MCW.pdf), vendor summary). IEC 60204-1 §7.5 (restart on restoration of voltage) itself was **not read**.

## 6. Rules: IEC 60204-1 and IEC 60364-5-54

| Rule | Text | Source |
|---|---|---|
| Stop categories | Cat 0 is the "immediate removal of power to the machine actuators" and Cat 1 is a controlled stop and then removal; an e-stop is Cat 0 or 1 | [MCW](https://www.motorcontrolwarehouse.co.uk/media/pdf/E-Stop%20safety%20measures%20-%20MCW.pdf) (vendor summary of 60204-1); Kollmorgen: the category is "determined by a risk evaluation" |
| Means | "shut down using electromechanical switch gear"; "Emergency Off is done by switching off the supply energy by electro-mechanical switching devices" | MCW; [Kollmorgen](https://www.kollmorgen.com/en-us/developer-network/stop-and-emergency-stop-function) (vendor) |
| Device | positive-opening NC contacts; latching; red on yellow | MCW (vendor) |
| Reset | "The reset must not initiate a restart"; priority over all other functions | Kollmorgen (vendor) |
| Bonding scope | PE terminal + protective conductors + conductive structural and **exposed conductive parts** of the equipment and machine (class II parts excluded) | [60204-1:2016 §8.2.1 excerpt](https://www.circuitsonline.net/forum/file/115900) (standard) |
| Separate PE size | "2,5 mm² Cu ... if protection against mechanical damage is provided; 4 mm² Cu ... if ... not provided" | §8.2.2 (standard) |
| No switch | "shall not incorporate a switching device"; removing a part must not break bonding of the rest | §8.2.3 (standard) |
| PE points | marked PE / symbol / GREEN-AND-YELLOW; "not intended ... to attach appliances or parts" | §8.2.4 (standard) |
| Leakage | > 10 mA in a PE conductor needs integrity measures (e.g. 10 mm² Cu) | §8.2.6 (standard) |
| PE vs line | S ≤ 16 mm²: S_PE = S; 16–35: 16; > 35: S/2 | [Schneider EIG](https://www.electrical-installation.org/enwiki/Sizing_of_protective_earthing_conductor) (summary of 60364-5-54) |

60204-1 **Table 1** itself was not in the excerpt. The IET forum notes the 2018 text ties it to the incoming line conductors ([IET](https://engx.theiet.org/f/discussions/20964/en-60204-and-protective-conductors)). **For aicad (derived):** bond the 6061 base plate, the frame and each supply's FG to one PE stud. Use green-yellow at least the size of the feed conductor inside the cord, and **2.5 mm²** for any loose bonding jumper run in protected routing (4 mm² if exposed). The leakage is LRS-350 **< 2 mA at 240 VAC** (maker) plus unknown amounts from the LRS-50 and the governor, which stays far below the 10 mA threshold if they are similar. **UL 508A: not read.**

## 7. Cords, internal wire, terminals, earth stud

| Item | Rating | Source |
|---|---|---|
| H05VV-F 0.75 / 1.0 / 1.5 mm² | **6 / 10 / 16 A**; 300/500 V; per IEE 17th ed. Table 4F3B; ambient factors 0.91 (35 °C) to 0.41 (55 °C) | [Multicomp Pro 318-Y](https://cdn3.components.ru/pdf/902384.pdf) (maker) |
| H03VV-F 0.5 / 0.75 | 3 / 6 A; 300/300 V | [Eland](https://static.rapidonline.com/pdf/566441_v1.pdf) (maker) |
| C13 cord set | Schurter 6051.2083, CEE 7/7 to C13, **H05VV-F 3G1.0**, 3 m; A/V not on the page | [DigiKey](https://www.digikey.ie/en/products/detail/schurter-inc/6051-2083/2682490) (vendor) |
| UL1015 16 AWG | 29.5 / 27 / **24.5 A** at 20 / 30 / 40 °C; 105 °C, 600 V | [Farnell](https://www.farnell.com/datasheets/608469.pdf) (maker); **18 AWG not read** |
| TE miniature FASTON (6.3 tab) | **7 A** continuous, 14 A intermittent, 22–18 AWG, UL 310 | [TE QRG](https://www.te.com/content/dam/te-com/documents/appliances/global/miniature-faston-receptacle-qrg.pdf) (maker) |
| Mean Well wire table | AWG 18–8 = 0.75–6 mm² for 6–40 A; 80 % for 5 or more wires | [MW manual](https://www.electrokit.com/upload/product/41017/41017959/Enclosed Type.pdf) (maker) |

So 3G1.0 (10 A) matches a 10 A inlet and fuse at 230 V. A 3G0.75 cord (6 A) only matches a ≤ T6.3A setup and does not carry the 115 V case (derived). The full-size 250 FASTON 18–14 AWG rating, H07V-K 1.0 mm² and the IEC 60320 C13 rating were **not read**.

**Earth stud (vendor/forum only):** "an isolated chassis stud with star lock washer"; "safety earth grounding screws cannot be used for any other purpose"; "the standards seem to require dedicated fasteners for the safety ground" ([music-electronics-forum](https://music-electronics-forum.com/forum/amplification/guitar-amps/build-your-amp/39721-requirements-for-earth-safety-ground-using-iec-socket)). A second locking nut is the "general opinion" even with a shakeproof washer ([IET](https://engx.theiet.org/f/wiring-and-regulations/21491/earth-bonding-points---use-of-double-nutting-or-jam-nuts/66748)). The PE from the inlet goes "directly to the equipment chassis" ([DigiKey forum](https://forum.digikey.com/t/protective-earth-for-safety-certification/52485)). The **"each conductor on its own nut" rule was not found** in any source read. The fit to aicad is a **dedicated M5 (or M4) stud**: serrated washer, inlet PE ring, nut, then bonding rings, then a lock nut. That is good practice, not a sourced rule. 60204-1 §8.2.4 says PE points are not for attaching parts.

## 8. Controller inputs: MKS DLC32, FluidNC, grbl

| Finding | Source |
|---|---|
| Power in "DC12v/24v"; wiring manual `doc/DLC32 wiring manual.pdf` (**not read**); machine definition in MKS-DLC32-FIRMWARE (**not read**: the GitHub tree refused the fetch, robots) | [makerbase GitHub](https://github.com/makerbase-mks/MKS-DLC32) (maker) |
| "There are no spare pins on this board that would allow you to configure a feed hold function"; "That J5 connector is the MCU reset line, if you short it out it will simply reset the ESP32" (dart1280) | [V1E forum](https://forum.v1e.com/t/starting-with-mks-dlc32/41732/26) (vendor/forum) |
| Probe on **gpio.22**; I2S out bck gpio.16, data gpio.21, ws gpio.17; stepper enable I2SO.0, X step/dir I2SO.1/2 | [V1E forum](https://forum.v1e.com/t/grbl-esp32-wifi-controller-board-by-makerbase/31418) (forum) |
| FluidNC syntax `control: reset_pin: gpio.2:pu:low` (on another board); the reset leaves an alarm | [V1E forum](https://forum.v1e.com/t/fluidnc-reset-pin/50824) (forum) |
| "FluidNC does not support an estop" | [V1E forum](https://forum.v1e.com/t/e-stop-with-jackpot/40206) (forum) |
| "Emergency stops should cut ALL power"; "Feedhold, reset, door could all be used" (Peter Van Der Walt, OpenBuilds) | [OpenBuilds](https://builds.openbuilds.com/goto/post?id=113674) (forum) |

**For aicad:** the DLC32 has no sourced e-stop, door or hold input beyond X/Y/Z limit and probe. Its only control is J5, the ESP32 reset. The e-stop therefore lives entirely on the mains side (§5). As an option, the second NC can feed J5 or a limit input, so the controller also learns of the stop. That is a convenience, not a safety function. The FluidNC wiki's list of control pins (`feed_hold_pin`, `safety_door_pin`, `cycle_start_pin`) and the grbl wiki's e-stop page were **not read**.

## 9. Electronics-bay cover

| Item | Value | Source |
|---|---|---|
| Clearance | "a 10-15 cm clearance must be kept when the adjacent device is a heat source"; "Fans and ventilation holes must be kept free from any obstructions"; non-standard orientation needs output derating | [MW enclosed-type manual](https://www.electrokit.com/upload/product/41017/41017959/Enclosed Type.pdf) (maker) |
| LRS-350 | fan control "RTH3≧50℃ FAN ON, ≦40℃ FAN OFF"; the EMC test was on a 360 x 360 x 1 mm metal plate; FG "must be connected to earth ground" | [LRS-350 spec](https://www.meanwell.com/Upload/PDF/LRS-350/LRS-350-SPEC.PDF), manual (maker) |
| IP2X | "jointed test finger of 12 mm Ø, 80 mm length" kept clear of hazardous parts; the solid-object digit 2 is a 12.5 mm sphere; IP1X is a 50 mm sphere | [IEC 60529 chart](https://www.saginawcontrol.com/instman/IEC IP Rating Chart.pdf) (standard summary) |

The earlier report "Power and wiring ratings" lists the LRS-350 as convection-cooled. This fetch of the same spec reads a fan on/off line, so check the airflow arrow in the drawing before modelling the vents. No LRS-specific clearance in mm was read. **For aicad (derived):** a perforated or slotted 6061 cover, bonded to PE. Slots **< 12 mm** wide pass the IP2X finger in width only. The 12 mm figure is the finger's diameter, and passing also needs the finger, which is 80 mm long, to stay clear of live parts, so standoff matters too. Keep the supplies' fan and vent faces unobstructed. The governor's own case and the LRS terminal covers must be checked separately (**not read**).

## What the model needs, in one list

- Inlet: KD, 66.5 x 27.5 cut-out (inferred), 1.5–2.5 mm panel for snap-in or ≤ 8 mm for screw-on, 4.8 mm QC, 10 A/250 V, 2-pole switch, 2-pole fuse.
- Fuse: 218 T8A or T10A at 230 V, 80–100 A breaking; at 115 V a 15 A inlet is needed instead (derived).
- Contactor: LC1K0610P7/G7 on DIN rail, 45 x 58 x 57, 1 NO aux holding in.
- Buttons: XB5AS8444 (2NC, Ø40) and XB5AA31 (1NO, green), 22 mm holes, 1–6 mm panel, ≤ 82 / 52 mm deep.
- PE: one dedicated stud. Base plate, frame, cover and supply FGs bonded; green-yellow, 2.5 mm² protected bonding jumpers.
- Checks for `electrics_ok`: the fuse is at least the load / 0.75; the fuse and cord are within the inlet rating; the contact AC-15 rating is at least the coil current; the PE size follows the 60204-1 §8.2.2 rule; the leakage sum stays below 10 mA.

Cost: about 66 tool calls (about 40 WebSearch/WebFetch reads plus searches, about 4 local), with about 10 min of research wall time and about 15 min overall. Stuck points: Schurter drawings unlabelled, GitHub tree blocked by robots, the FluidNC wiki and grbl wiki not reached, diynot blocked.
