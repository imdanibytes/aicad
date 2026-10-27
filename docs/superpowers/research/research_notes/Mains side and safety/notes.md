# Mains side and safety: raw notes

Read 2026-10-26 with WebSearch and WebFetch only (plain fetches through a summarising model, so every "quote" below is what the fetch returned; drawings never survive the fetch). Labels: **maker** = maker's datasheet or a distributor copy of it; **standard** = a standard quoted from a public excerpt or summary; **vendor/typical** = reseller, forum or third-party figure.

## 1. Fused, switched IEC C14 inlet

### Schurter KD (C14 + fuseholder 1-/2-pole + 2-pole switch + optional voltage selector), maker
- Web datasheet: https://at.schurter.com/en/datasheet/KD
  - "10 A / 250 VAC; 50 Hz" (IEC); "10 A / 250 VAC; 60 Hz" (UL/CSA)
  - "for fuse-links 5 x 20 / 6.3 x 32 mm"; "1-/2-pole, Shocksafe category PC2 acc. to IEC 60127-6"
  - "Rocker switch 2-pole, non-illuminated, acc. to IEC 61058-1"; 1-pole switch "on request"
  - Panel thickness: screw "max 8 mm"; snap-in "1.5/2/2.5 mm"; screw torque "max 0.5 Nm"
  - "Quick connect terminals 4.8 x 0.8 mm, tin-plated"
  - "Suitable for appliances with protection class I acc. to IEC 61140"; "front side IP40 acc. to IEC 60529"
  - Dielectric "3 kVAC between L-N", "4 kVAC between L/N-PE"
- Maker PDF: https://www.schurter.com/bundles/snceschurter/epim/_ProdPool_/newDS/en/typ_KD.pdf
  - Same ratings; operating temp -25 to 70 °C.
  - Drawing numbers, unlabelled: screw-on "66.2, 30, 83.5, 27.2, 75.5, 230, 55, 18, 66.5 (+0.2/0), 27.5 (+0.2/0), 2.2, 2, R 3, R 4.5, R 6, R 3.1, 27.5 ø 3.2, ø 6.3x90°"; snap-in "66.2, 30, 69, 230, 66.5 (+0.2/0), 27.5 (+0.2/0), 55, 18, 27.2 ..."; screw-on "M3/ø 3.6".
  - INFERENCE (not labelled): cut-out 66.5 x 27.5 mm (+0.2/0, the only toleranced pair, common to both mountings); screw-on flange 83.5 long with 75.5 screw centres (M3, ø3.2/3.6 holes, ø6.3x90° countersink); snap-in flange 69; 55 likely depth (not confirmed).
- Older Farnell copy (2017-05-08) https://www.farnell.com/datasheets/2351262.pdf and https://www.farnell.com/datasheets/1830753.pdf: "UL/CSA 10A / 125VAC; 60Hz" -- conflicts with the current web page's 250 VAC. Use the current maker page.
- PE terminal: diagrams show a terminal labelled "E"; no separate PE rating stated.

### Schurter DD11 (C14 + 5x20 fuseholder 1-/2-pole + 2-pole switch), maker
- RS listing https://ie.rs-online.com/web/p/iec-filters/0478078 (DD11.0121.1110): "10A", "250V", "5 x 20 mm fuse holders", "2 Pole", "Screw fixing from front and back"
- RS copy of datasheet https://docs.rs-online.com/dd66/0900766b81148d4e.pdf: IEC "10 A / 250 VAC, 50 Hz"; UL/CSA "8 A / 250 VAC, 60 Hz (7 A with cover, 8 A without cover)"; ">2.5 kVAC L-N; >3 kVAC L/N-PE"; -25 to 85 °C; pin temp 70 °C at 10 A; screw-on "max 8 mm", rear "max 2 mm"; QC "4.8 x 0.8 mm"; drawing terminals "PE N L"; overall length "65" (other numbers unlabelled: 46.7, 27.7, 30.5, 47.1 ±0.15, 56 ±0.10, 28.1, 31.5 ...)
- Current web page https://at.schurter.com/en/datasheet/DD11: "10 A / 250 VAC; 60 Hz" UL/CSA (newer than the RS copy); "Quick connect terminals 4.8 x 0.8 mm"; no 6.3 mm variant mentioned.

### Qualtek 719W / 723W: vendor only
- DigiKey 719W-00/03 https://azcus.digikey.com/en/products/detail/qualtek/719W-00-03/245543: 10 A, 250 VAC, "Fuse Holder, Drawer", "Twin Fused", QC "0.189" (4.8mm)", switch "-" (none), cutout "Variable Size". Qualtek PDF not read.
- 723W-X2-04 DigiKey page: only "Module IEC 320-C14 Panel Mount, Snap-In". Not read.
- No 6.3 mm QC fused+switched module datasheet was read. (l-com "6.3mm quick connect 2x fuseholders" listings exist: https://www.showmecables.com/l-com-ac-pem-c14-10mm-panel-snap-in-63mm-quick-connect-2x-fuseholders -- not read.)

## 2. Littelfuse 218 and Fuseology
- Maker PDF https://littelfuse.com/%7E/media/electronics/datasheets/fuses/littelfuse_fuse_218_datasheet.pdf.pdf
  - All 3.15-10 A ratings "250 V".
  - Interrupting: 4 A "40 A @ 250 VAC"; 5 A "50 A @ 250 VAC"; 6.3 A "63 A @ 250 VAC"; 8 A "80 A @ 250 VAC"; 10 A "100 A @ 250 VAC"; 3.15 A unclear ("35 A @ 250 VAC" near the top of the table, row mapping unclear).
  - 150 %: "60 minutes, Minimum" (0.125-6.3 A), "30 minutes, Minimum" (8-16 A); 210 %: "120 sec., Maximum"; 275 %: "600 ms., Min.; 10 sec. Max."; 400 %: "150 ms., Min.; 3 sec. Max."; 1000 %: "20 ms., Min.; 300 ms. Max."
  - "Meets the IEC 60127-2, Sheet 3 specification for Time-Lag fuses"
  - Approval file numbers garbled ("E10480 0.032A-16A", "29862 0.032A - 10A; 15A", "2300869 0.032A - 6.3A", "40013496 0.032A - 10A"); agency mapping not read.
- Fuseology https://info.littelfuse.com/hubfs/Fuseology%20Design%20Guide.pdf (maker guide)
  - "it is recommended that fuses be operated at no more than 75 % of the nominal current rating" (25 °C)
  - "The current rating of a fuse is typically derated 25% for operation at 25 ºC to avoid nuisance opening."
  - "Ambient temperature effects are in addition to the normal rerating."
  - "a UL Listed/CSA Certified fuse cannot meet the requirements of the IEC 60127 series"; IEC 60127-2 SS1: "the fuse cannot open at 150% of In"
  - Pulse: "the I2t of the waveform is no more than 20% of the nominal melting I2t rating"; 100,000 pulses at 22 % of melting I2t.

## 3. E-stop, Schneider Harmony XB5 (maker datasheets)
- XB5AS8445 (1NO+1NC, Ø40 mushroom, turn to release) https://www.farnell.com/datasheets/2338567.pdf
  - "6 A at 120 V, AC-15, A600 conforming to EN/IEC 60947-5-1"; "3 A at 240 V, AC-15, A600"
  - DC-13 given at 600/250/125 V only; durability line "0.5 A at 24 V, DC-13" (electrical durability context)
  - Ith "10 A conforming to EN/IEC 60947-5-1"
  - "Mounting diameter 22 mm"; "clamping thickness: 1 to 6 mm / 0.04 to 0.24 in."; "Depth 82 mm" (reference point not stated); "Red mushroom Ø 40 mm unmarked"
  - "With positive opening conforming to EN/IEC 60947-5-1 appendix K"; "EN/ISO 13850"; mechanical "300000 cycles"
- RS PDF https://docs.rs-online.com/1d72/A700000015937932.pdf (fetch named it "XB5AS84445", title "2NC", terminal list shows one NC: inconsistent): AC-15 6 A/120 V, 3 A/240 V (A300); DC-13 0.55 A/125 V, 0.27 A/250 V (Q300); Ith 10 A; positive opening Annex K; "Mounting diameter 22.5 mm"; clamping 1-6 mm; "Depth 73.2 mm"; ISO 13850, IEC 60947-5-5; "10000000 cycles".
- XB5AS8444 = 2NC per Farnell title "EMERGENCY STOP SW, DPST-NC, 6A, 120VAC" (https://nl.farnell.com/schneider-electric/xb5as8444/emergency-stop-sw-dpst-nc-6a-120vac/dp/2780588) -- title only.
- ZBE102 (1 NC block) https://www.one-elec.com/en/single-contact-block-silver-alloy-screw-clamp-terminal-1-nc-zbe102.html (reseller copy of SE data): "1 NC"; positive opening "conforming to EN/IEC 60947-5-1 appendix K"; Ith "10 A"; "3 A at 240 V, AC-15, A600"; "6 A at 120 V, AC-15, A600"; DC-13 "0.1 A at 600 V", "0.27 A at 250 V", "0.55 A at 125 V"; "<= 2 x 1.5 mm² with cable end"; ">= 1 x 0.22 mm² without cable end"; XB4/XB5.
- IDEC XW1E, Eaton M22: not read.

## 5. Start pushbutton XB5AA31 (green flush, 1 NO), maker
- https://iportal.se.com/Contents/docs/SQD-XB5AA31_DATA%20SHEET.PDF (redirected from iportal2): "1 NO"; "6 A at 120 V, AC-15, A600"; "3 A at 240 V, AC-15, A600"; DC-13 0.1/600, 0.27/250, 0.55/125 V; Ith "10 A"; "0.87 in (22 mm)"; "Depth 2.05 in (52 mm)"; width "1.18 in (30 mm)"; "10000000 cycles". Clamping thickness not on page.

## 4. Contactor
- LC1K0610P7 (230 VAC coil), maker https://www.farnell.com/datasheets/2334824.pdf: AC-3 "6 A at <= 440 V"; "1.5 kW" at 220-230 V; free-air thermal 20 A at <= 50 °C; coil 230 V 50/60 Hz; inrush "30 VA at 20 °C"; sealed "4.5 VA at 20 °C"; aux "1 NO"; 45 x 58 x 57 mm; "Rail or plate"; solid 1.5-4 mm², flexible 0.75-4 mm², with end 0.34-2.5 mm²; 1.3 N·m.
- LC1K0610G7 (120 VAC coil), maker https://docs.rs-online.com/c7de/A700000013196362.pdf: "6 A (at <60 °C) at <= 440 V AC AC-3"; Ith "20 A (at 60 °C)"; "1.5 KW at 220...230 V AC 50/60 Hz AC-3"; coil "120 V AC 50/60 Hz"; "30 VA (at 20 °C)" inrush; "4.5 VA (at 20 °C)" hold; "1 NO"; 45 x 58 x 57; plate or rail; "0.8…1.3 N.M ... Philips No 2"; "10 Mcycles". AC-1 and 120 V hp not given.
- Finder 22.34.0.230.4720 (radiolocman mirror) https://www.radiolocman.com/datasheet/data.html?di=101494: 3NO+1NC, 25 A, 250 V contacts, coil 230 V AC/DC, "2 VA", 35 x 84 x 60.8 mm, DIN rail, "AC/DC silent coil (with varistor protection)". 22.32 not read. ABB AF09/B6, LC1D09 not read.

## 6. Wiring rules
- IEC 60204-1:2016 clause 8 excerpt (forum attachment) https://www.circuitsonline.net/forum/file/115900 (standard, excerpt)
  - 8.2.1: "The protective bonding circuit consists of the interconnection of:" PE terminal(s), protective conductors, conductive structural parts and exposed conductive parts of the electrical equipment, conductive structural parts of the machine. "Exposed conductive parts of equipment in accordance with 6.3.2.3 shall not be connected to the protective bonding circuit" (6.3.2.3 = class II / double insulation).
  - 8.2.1 wording "which does not form part of a cable or which is not in a common enclosure with the line conductor"
  - 8.2.2 "Each protective conductor shall:" ... "2,5 mm2 Cu or 16 mm2 Al if protection against mechanical damage is provided;" "4 mm2 Cu or 16 mm2 Al if protection against mechanical damage is not provided."
  - 8.2.3: "The protective bonding circuit shall not incorporate a switching device"; when "a part is removed for any reason" "the protective bonding circuit for the remaining parts shall not be interrupted."
  - 8.2.4: "The protective conductor connecting points are not intended, for example, to attach appliances or parts."; marked with PE symbol/letters or "the bicolour combination GREEN-AND-YELLOW".
  - 8.2.6: "Where electrical equipment has an earth leakage current that is greater than 10 mA AC or DC in any protective conductor" -> integrity measures (e.g. 10 mm² Cu).
  - Table 1 itself: not in excerpt.
- IET forum on 60204-1 Table 1 https://engx.theiet.org/f/discussions/20964/en-60204-and-protective-conductors: 2018 text ties Table 1 to "the size of the associated line conductors"; "Table 1 deals with the sizing of the external protective conductor" (interpretation dispute).
- IEC 60364-5-54 simplified, Schneider EIG wiki https://www.electrical-installation.org/enwiki/Sizing_of_protective_earthing_conductor (summary): "Sph ≤ 16 mm2 : SPE = Sph"; "16 < Sph ≤ 35 mm2 : SPE = 16 mm2"; "Sph > 35 mm2 : SPE = Sph / 2"; separate PE "2.5 mm2 if the PE is mechanically protected", "4 mm2 if the PE is not mechanically protected". Table 54.2 not quoted by number.
- Stop categories, MCW guide https://www.motorcontrolwarehouse.co.uk/media/pdf/E-Stop%20safety%20measures%20-%20MCW.pdf (vendor summary of EN/IEC 60204-1): Cat 0 "stopping by immediate removal of power to the machine actuators/motors (uncontrolled stop)"; Cat 1 "a controlled stop with power available to the machine actuators/motors to achieve the stop"; E-stops category 0 or 1; "the supply of power is shut down using electromechanical switch gear, mains isolator."; "The contacts on the emergency stop device shall be positive opening normally closed contacts."; "The reset shall only prepare the machine to be put back in operation and not restart the machine."; "The emergency stop device shall be red, any background shall be yellow."; "It shall only be possible to switch on the supply of power after all emergency switching off commands have been reset."; latching "if the normally-closed contact opens the mechanism must latch".
- Kollmorgen https://www.kollmorgen.com/en-us/developer-network/stop-and-emergency-stop-function (vendor summary): "The Stop Category for the Emergency Stop must be determined by a risk evaluation of the machine."; "Emergency Off is done by switching off the supply energy by electro-mechanical switching devices."; "The reset must not initiate a restart."; "Emergency Stop must have priority over all other functions and controls in all operating modes."
- 60204-1 7.5 (restart on restoration of voltage): not read (search returned only product pages).
- UL 508A: not read.
- LRS-350 leakage: see 9.

## 7. Cords and wire
- H05VV-F, Multicomp Pro 318-Y datasheet https://cdn3.components.ru/pdf/902384.pdf (maker): 0.75 mm² "6" A, 1.0 "10", 1.5 "16" (single- and three-phase); "in accordance with Table 4F3B of the 17th Edition of IEE Wiring Regulations"; 300/500 V; ambient derating "0.91" at 35 °C to "0.41" at 55 °C (60 °C cords table, 4F3A); conductor 60 °C stated under voltage drop table; base ambient not stated.
- H03VV-F, Eland https://static.rapidonline.com/pdf/566441_v1.pdf: 0.5 "3" A, 0.75 "6" A; 300/300 V.
- IEWC H05VV-F https://media.iewc.com/SpecificationSheets/H05VV-F_SS.pdf: "300/500V", -40..70 °C, no ampacity. LAPP https://www.farnell.com/datasheets/1972012.pdf: no ampacity.
- C13 cord: Schurter 6051.2083 "CEE 7/7 To IEC 320-C13", H05VV-F3G1.0, 3.00 m (https://www.digikey.ie/en/products/detail/schurter-inc/6051-2083/2682490); current/voltage not on page. IEC 60320 C13 10 A rating: not read.
- UL1015: Farnell https://www.farnell.com/datasheets/608469.pdf is 16 AWG only: "at 20°C : 29.5A." "at 30°C : 27A." "at 40°C : 24.5A."; "105°C"; "600V ac, 750V dc". 18 AWG not read. H07V-K: not read.
- TE miniature FASTON (mates .250 x .032 tab) https://www.te.com/content/dam/te-com/documents/appliances/global/miniature-faston-receptacle-qrg.pdf (maker): "continuous current rating up to 7 amps", intermittent to 14 A; "22 through 18 gauge"; "UL 310 and CSA C 22.2 No. 153". Standard 250 FASTON 18-14 AWG rating: not read.
- Earth stud practice (forum, vendor/typical only):
  - https://music-electronics-forum.com/forum/amplification/guitar-amps/build-your-amp/39721-requirements-for-earth-safety-ground-using-iec-socket: "an isolated chassis stud with star lock washer" (tedmich); "The single-purpose bolt for the IEC ground is to keep 'hands off' for that function" (eschertron); "the standards seem to require dedicated fasteners for the safety ground" (Tom Phillips); "safety earth grounding screws cannot be used for any other purpose" (R.G., citing a guidebook, section unknown).
  - https://engx.theiet.org/f/wiring-and-regulations/21491/earth-bonding-points---use-of-double-nutting-or-jam-nuts/66748: "general opinion" favours a second locking nut "(even where a coil or shakeprook washer is provided)" (Toby Lewis); BS 7671 526 cited.
  - https://forum.digikey.com/t/protective-earth-for-safety-certification/52485: "the ground/earth conductor from a power entry module is typically connected directly to the equipment chassis" (rick_1976).
  - "Each conductor on its own nut": not found in any source read.

## 8. MKS DLC32 / FluidNC / grbl
- https://github.com/makerbase-mks/MKS-DLC32: power "DC12v/24v"; wiring manual `doc/DLC32 wiring manual.pdf` (not read); firmware repo https://github.com/makerbase-mks/MKS-DLC32-FIRMWARE (README: `default_envs = mks_dlc32_v2_1`); Machines folder fetch refused (robots_disallowed). Machine definition: not read.
- V1E forum https://forum.v1e.com/t/starting-with-mks-dlc32/41732/26, dart1280: "There are no spare pins on this board that would allow you to configure a feed hold function"; "That J5 connector is the MCU reset line, if you short it out it will simply reset the ESP32".
- V1E forum https://forum.v1e.com/t/grbl-esp32-wifi-controller-board-by-makerbase/31418: "I used the probe pin, gpio.22." (turbinbjorn); I2S "bck_pin: gpio.16", "data_pin: gpio.21", "ws_pin: gpio.17", "shared_stepper_disable_pin: I2SO.0", X "step_pin: I2SO.1", "direction_pin: I2SO.2" (jeffeb3); servo "output_pin: gpio.27".
- FluidNC reset pin, V1E https://forum.v1e.com/t/fluidnc-reset-pin/50824: `control: reset_pin: gpio.2:pu:low` (6x CNC controller); controller goes into alarm after reset.
- V1E https://forum.v1e.com/t/e-stop-with-jackpot/40206: "I see that FluidNC does not support an estop." (Ryan J).
- OpenBuilds https://builds.openbuilds.com/goto/post?id=113674, Peter Van Der Walt: "Emergency stops should cut ALL power."; "Wiring to Grbl: In all my life I have never seen an emergency worth trying to recover from."; "Feedhold, reset, door could all be used".
- FluidNC wiki control-pin list (feed_hold_pin, safety_door_pin, cycle_start_pin): not read (search did not reach wiki.fluidnc.com). grbl wiki e-stop page: not read.

## 9. Enclosure / ventilation
- LRS-350 spec https://www.meanwell.com/Upload/PDF/LRS-350/LRS-350-SPEC.PDF (maker): "<2mA / 240VAC" leakage; "60A/115VAC 60A/230VAC" inrush; "6.8A/115VAC 3.4A/230VAC"; withstand "I/P-O/P:3.75KVAC I/P-FG:2KVAC O/P-FG:0.5KVAC"; "FAN ON/OFF CONTROL", "RTH3≧50℃ FAN ON, ≦40℃ FAN OFF"; EMC test "mounting the unit on a 360mm*360mm metal plate with 1mm of thickness"; "Please refer to : http://www.meanwell.com/manual.html". (Earlier report "Power and wiring ratings" listed LRS-350 as convection: this fetch reads a fan-control line; check the drawing.)
- Mean Well enclosed-type installation manual (electrokit copy) https://www.electrokit.com/upload/product/41017/41017959/Enclosed Type.pdf (maker): "a 10-15 cm clearance must be kept when the adjacent device is a heat source"; "Fans and ventilation holes must be kept free from any obstructions."; other orientations "will require a de-rating in output current"; "The ground(FG) must be connected to earth ground."; wire table AWG 18-8 = 0.75-6 mm², 6-40 A; "de-rated to 80%" for 5 or more wires.
- IEC 60529 chart (Saginaw) https://www.saginawcontrol.com/instman/IEC IP Rating Chart.pdf (standard summary): digit 1 "sphere of 50 mm Ø"; digit 2 "The jointed test finger of 12 mm Ø, 80 mm length,shall have adequate clearance from hazardous parts"; solid objects 2 = "12.5 mm" sphere.
- Finger-safe slot width figure: none read beyond the 12 mm finger / 12.5 mm sphere.
