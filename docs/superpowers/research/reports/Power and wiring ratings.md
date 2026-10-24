# The 48 V rail is spindle-bound, and the weakest link is a 0.75 mm² core, not a terminal

aicad's power budget should sum each load's **supply-side** current, not its nameplate current, and then compare the sum with a supply row that carries its rated current, its overload or peak figure and its protection mode. The router's three 2.8 A steppers draw at most about **two-thirds of phase current from the supply** (Gecko: "67 %"; Leadshine: "typically 50%～70% of motor current" for unregulated supplies), so the three together come to at most about 270 W at 48 V. The 500 W spindle alone is 500 W. A single 48 V rail therefore needs about 770 W before headroom, and Mean Well's own FAQ suggests running its supplies at 70 % load, so no LRS-600 covers it. The practical split, which the spindle kits already make, is a spindle supply, an LRS-350-48 for the drivers, and a separate 24 V rail for the MKS DLC32, which takes only **12 V or 24 V** ([makerbase GitHub](https://github.com/makerbase-mks/MKS-DLC32)). Mean Well's datasheets give everything a supply row needs except the derating curve, which is a graphic whose values did not survive any text extraction. The spindle kits are unbranded, and the evidence says the common "500 W ER11 kit" is a **100 V motor on a 0–100 V, 6 A supply** with a 0–10 V "MACH3" input. A 48 V version exists only in listing titles, and a 48 V supply caps a 100 V motor at about half speed. Current ratings end to end are well sourced for conductors: igus prints a per-datasheet table at 30 °C, from **10 A for 0.5 mm² to 21 A for 1.5 mm²**, and the figures differ by family (CF5 gives 12 A at 0.75 mm², CF130.UL gives 14 A). Board terminals are rated 10–16 A, DIN-rail terminals 24 A, and ferrules carry no rating of their own. At 40 °C ambient a CF5 0.75 mm² core carries exactly the spindle's 10.4 A, so the conductor is the binding link, and 1.0 mm² or more is the sound choice. Two ratings in aicad's own data conflict with their cited page: GX16 (the Olimex page now says 20 A) and the Phoenix ferrule (now opened: it gives no current at all).

## Supplies: the rows Mean Well publishes

Mean Well's 2024–25 spec sheets were read through WebFetch (curl is refused by the session proxy). Every figure below is from the maker's PDF. Drawing callouts come out unlabelled, so hole patterns are inferred. The derating curves came out as axis ticks only.

| Model | V | A | W | Eff. typ | Overload / peak | Protection mode | Inrush typ | AC in typ (115/230) | L x W x H | Threads | Cooling, range | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| LRS-350-24 | 24 | 14.6 | 350.4 | 88 % | 110–140 %; 150 % peak ≤ 1 s | hiccup, auto-recovery | 60 A / 60 A | 6.8 / 3.4 A | 215 x 115 x 30 | 4-M4 both sides L=5; 4-M4 L=3 | convection, −25…+70 °C | [LRS-350 2025-09-12](https://www.meanwell.com/Upload/PDF/LRS-350/LRS-350-SPEC.PDF) |
| LRS-350-48 | 48 | 7.3 | 350.4 | 89 % | as above | fetch read "latch off, re-power" (unsure) | as above | as above | as above | as above | as above | same |
| LRS-600-48 | 48 | 12.5 | 600 | 92 % | 105–150 % | 4 min cool-down before restart | 35 A / 60 A | 12 / 7.5 A | 225 x 124 x 41 | 8-M4 both sides L=6; 4-M4 L=3 | fan on ≥ 50 °C, −20…+65 °C | [LRS-600 2025-09-12](https://www.meanwell.com/Upload/PDF/LRS-600/LRS-600-SPEC.PDF) |
| LRS-600-24 | 24 | 25 | 600 | 91 % | as above | as above | as above | as above | as above | as above | as above | same |
| RSP-500-48 | 48 | 10.5 | 504 | 89.5 % | 105–130 % | **constant current limiting**, auto-recovery | 20 A / 40 A | unclear mapping | 230 x 127 x 40.5 | 4-M4 both sides L=5; "5-M4 L=4" | fan, −30…+70 °C | [RSP-500 2025-09-26](https://www.meanwell.com/Upload/PDF/RSP-500/RSP-500-SPEC.PDF) |
| SE-600-48 | 48 | 12.5 | 600 | 88 % | 105–125 % | shut down, re-power | 30 A / 60 A | 12 / 7.5 A | 247 x 127 x 63.5 | 4-M3 L=4 | −20…+60 °C | [SE-600 2024-09-30](https://www.meanwell.com/Upload/PDF/SE-600/SE-600-SPEC.PDF) |

The LRS-350's base callouts read 32.5 + 150 + 32.5 = 215 and 32.5 + 50 + 32.5 = 115. That suggests four M4 holes on a centred **150 x 50 mm** rectangle, but it is an inference from unlabelled numbers ([Arrow's conversion](https://static6.arrow.com/aropdfconversion/75b4482273cfbaa4672b1efa23cd06e9dbf3eec3/lrs350spec.pdf) gives the same sequence). The LRS-350 terminal strip is nine positions: L, N, FG, three −V and three +V. No sheet gives its pitch, wire range or torque. Altitude derating is **5 °C per 1000 m above 2000 m** on the LRS sheets. The mode matters for a motor load. Mean Well's FAQ says motors cause "high output surge current" at turn-on and recommends supplies "with constant current limiting protection", which the RSP has and the LRS (hiccup) and SE (latch) do not ([Mean Well FAQ Q9](https://www.meanwell.com/es/qa.aspx?c=10)). The LRS-350's 150 % for 1 s is the only peak rating in this set. **Not sourced:** the derating curves (load % at 50, 60 and 70 °C) and the UHP series.

## Spindle controller: the kit is a 100 V motor, and the 48 V controllers are 50 V boards

| Item | Rating | Control | Size | Source (label) |
|---|---|---|---|---|
| Kit supply/governor, 500 W | 110–240 VAC in; **0–100 V DC, up to 6 A** out | pot or "MACH3 0-10V input", soft-start PWM | not given | [VXB](https://vxb.com/products/0-to-100v-dc-pwm-power-supply-for-500w-brushed-spi) (reseller) |
| Kit spindle, 500 W ER11 | "work Voltage:100V DC", 3000–12000 rpm, 0.55 N·m, runout 0.03–0.05 | — | 52 mm clamp | [Tindie topdirect2023](https://tindie.com/products/topdirect2023/cnc-spindle-motor-kit-500w-spindel-power-supply) (reseller, retired) |
| 48 V spindle | "500W, DC48V, 12000RPM, 600mN.m" | — | 52 mm | [Walmart](https://www.walmart.com/ip/12592002249), [ManoMano](https://www.manomano.fr/p/52mm-spindle-motor-er11-collet-air-cooled-cnc-motor-for-milling-engraving-machine-dc48v-500w-12000rpm-600mnm-black-218665594) (snippet titles only) |
| PWM DC motor controller "60 A" | 10–50 V; 60 A max; **40 A rated** (Gotronik) or "60A continuous" (Motion Dynamics); 15 kHz; duty 5–100 %; idle 0.04 A | potentiometer only | PCB 122 x 87 x 32; cased 145/125 x 91 x 41; 308–380 g | [uelectronics](https://uelectronics.com/producto/controlador-de-velocidad-motor-dc-10-50v-60a-pwm-hho-rc/), [Gotronik](https://www.gotronik.pl/modul-sterownika-pwm-regulator-predkosci-silnika-dc-10-50v-60a-3000w-kartapdf-10701.html), [Motion Dynamics](https://www.motiondynamics.com.au/dc-10-50-v-60-a-pwm-motor-speed-controller.html) (resellers) |

No listing gives the motor's no-load or loaded current. aicad's 10.4 A is 500 W / 48 V (derived), and for the 100 V motor the same arithmetic gives 5 A, which fits the kit supply's 6 A. A user who put a 48 V supply and a PWM board on a Banggood 500 W kit rated 5500–12000 rpm could not get past about 5000 rpm ([Maker Forums, 2017](https://forum.makerforums.info/t/help-needed-chinese-500w-spindle-rpm-does-not-reach-high-end-limit-i-have/5110)). That is what a 100 V brushed motor at 48 V should do: 12000 x 48/100 ≈ 5800 rpm (derived). The DC52_500W row should therefore name its winding voltage, and a 48 V router either buys the 48 V-wound motor or keeps the kit's 100 V supply. The generic PWM boards top out at **50 V**, while an LRS-350-48 trims up to 52.8 V and an LRS-600-48 up to 52.8 V, so a supply trimmed high exceeds the controller (derived). None of the three listings shows an external PWM or 0–10 V input, so a GRBL spindle output cannot drive them without an add-on. That leaves the kit governor's 0–10 V input as the only sourced spindle interface.

## Stepper drivers: the supply sees two-thirds of phase current at most

| Source | Supply-current rule | Driver data | Label |
|---|---|---|---|
| Geckodrive G201X manual rev 5, 2010 | "maximum supply current is 67 % of the motor's rated phase current"; V = 32·√(L in mH); 4–25x motor rated V (another section: 4–20x) | 18–80 VDC; dissipation 1–13 W for 0–7 A; 63.5 x 63.5 x 21.5 | [maker copy](https://www.logosfoundation.org/instrum_gwr/bug/datasheets/G201X_Motor_Drive.pdf) |
| Leadshine DM332E rev 1.0, 2016 | unregulated: "typically 50%～70% of motor current", two 3 A motors on one 4 A supply; regulated: "OVERSIZE", e.g. 4 A supply for a 3 A motor; do not daisy-chain supply pins | 18–30 VDC, 3.2 A peak | [maker PDF](https://www.leadshine.com/upfiles/downloads/50e6793463cb20cb8af41a6cab207935_1689325908145.pdf) |
| Leadshine DM556 manual v1.0, 2009 | same wording | 20/36/45 V min/typ/max in the table, "+20 ~ +50VDC" in the text; 0.5–5.6 A peak, 4.0 A RMS; 280 g; idle current 60 % gives about 36 % of the heat | [maker copy](https://cdn.shopify.com/s/files/1/0250/8347/8109/files/DM556.pdf) |
| StepperOnline DM556T, ©2017 | same 50–70 % rule | 20–50 VDC (24–48 typ); 1.8–5.6 A peak; ~300 g; operating 0–50 °C | [maker copy](https://aws.robu.in/wp-content/uploads/2021/12/DM556T.pdf) |

The motor is rated 2.8 A and **0.9 Ω ±10 %** per phase, 1.26 N·m ([eBay, cncmotorseller, 23HE22-2804S](https://www.ebay.de/itm/315166636608), reseller). At standstill and full current its copper loss is 2 x 2.8² x 0.9 = **14.1 W** (derived). Under Gecko's ceiling each motor draws 0.67 x 2.8 = 1.88 A, or 90 W at 48 V. Three draw **270 W**, and the 50–70 % band gives 202–282 W (derived). Leadshine's "oversize for regulated supplies" note pulls the other way: it is about a regulated supply's current clamp on surges, not about the average current. aicad should take Gecko's 67 % as the steady figure and treat a hiccup-mode supply's peak rating as the surge check. No outline or hole spacing for the DM556/DM542 survived any text read, because they are in drawings. Oriental Motor was not reached.

## Conductors: igus, IEC 60204-1 and the AWG tables

| mm² | igus CF5 (PVC), 30 °C | igus CF130.UL, 30 °C | VDE 0298-4 groups 1/2/3, ≤ 30 °C | IEC 60204-1 via Kollmorgen, 40 °C: E / B2 / B2 two cables | AWG ≈ |
|---|---|---|---|---|---|
| 0.25 | 5 | 5 | 4 / 4.5 / 6 | — | 24 (0.205) |
| 0.34 | 7 | 7 | 6 / 6 / 9 | — | 22 (0.327) |
| 0.5 | 10 | 10 | 9 / 9 / 12 | — | 20 (0.519) |
| 0.75 | 12 | 14 | 12 / 12 / 15 | 10.4 / 8.5 / 6.8 | 18 (0.823) |
| 1.0 | 15 | 17 | 15 / 15 / 19 | 12.4 / 10.1 / 8.08 | — |
| 1.5 | 18 | 21 | 18 / 18 / 24 | 16.1 / 13.1 / 10.48 | — |
| 2.5 | 26 | (CF30: 30) | 26 / 26 / 32 | 22 / 17.4 / 13.92 | — |

The igus tables come from the "Electrical values (resistance & max. load)" page of each datasheet, following DIN EN 50289-1-2 and VDE 0298-4, and igus adds that the rating "depends on factors such as the individual environmental conditions and the type of installation" ([CF5 2015](https://static.chipdip.ru/lib/237/DOC028237898.pdf), [CF130.UL 2014](https://static.chipdip.ru/lib/158/DOC011158721.pdf), [CF30 2014](https://nonprod.docs.rs-online.com/b48c/0900766b8142e787.pdf), all copies of igus files). The 2012 catalogue that aicad already cites has no current table. igus's blog says its catalogue values also allow for the mechanical stress in a chain ([igus blog, 2020](https://blog.igus.eu/?p=16450)). The group columns are from an undated German catalogue page built on VDE 0298-4: group 1 is single cores in conduit, group 2 is multicore cable, and group 3 is free in air ([DESY mirror](https://www.zeuthen.desy.de/~sulanke/Projects/CTA/Dig_trigger/NectarCam/connectors/max_current_vs_mm2.pdf)). CF5 matches group 2 exactly. IEC 60204-1 Table 6 is "Beispiel für die Strombelastbarkeit (Iz) von PVC-isolierten Kupferleitern" ([VDE Verlag TOC](https://www.vde-verlag.de/previewpdf/70100523.pdf)). Its values reached the notes only through Kollmorgen's E and B2 columns ([Kollmorgen](https://www.kollmorgen.com/content/strombelastbarkeit-0)), so **B1, C and anything under 0.75 mm² are not sourced**.

Derating comes in three factors that multiply:

| Factor | Values | Source |
|---|---|---|
| Ambient (PVC, base 40 °C) | 30 °C 1.15, 35 °C 1.08, 40 °C 1.00, 45 °C 0.91, 50 °C 0.82, 55 °C 0.71, 60 °C 0.58 | [Kollmorgen](https://www.kollmorgen.com/content/strombelastbarkeit-0) |
| Loaded cores in one cable (≤ 10 mm²) | 5: 0.75, 7: 0.65, 10: 0.55, 14: 0.50, 19: 0.45, 24: 0.40, 40: 0.35, 61: 0.30 | VDE 0298-4 Table 26 via [Bayka](https://www.bayka.de/wp-content/uploads/2022/11/current-carrying-capacity-flexible-copper-cables-and-wires.pdf) |
| Cables grouped in a duct | two similar loaded cables: 0.8 | [Kollmorgen](https://www.kollmorgen.com/content/strombelastbarkeit-0) |
| Hook-up wire bundles | 4–6 conductors 0.80, 7–9 0.70, 10–20 0.50, 21–30 0.45, 31–40 0.40, 41+ 0.35 | [Remington rev 0](https://www.remingtonindustries.com/content/Remington%20Copper%20Hook-Up%20Wire%20Ampacity%20Charts.pdf) |

No source gives a factor specific to a drag chain. igus folds the chain into its table, so its 30 °C figure takes the ambient factor and the core-count factor and nothing more (inference). For the spindle: CF5 at 0.75 mm² is 12 A at 30 °C, and at 40 °C that becomes 12 x 1.00/1.15 = **10.4 A**, exactly the load (derived). A 1.0 mm² core (15 A, giving 13 A at 40 °C) leaves 25 %.

Hook-up wire by AWG:

| AWG | mm² | Ω/km | PowerStream "chassis" | PowerStream "transmission" | Remington 80 °C / 105 °C single, free air, 30 °C | Remington 105 °C, 2–3 in cable |
|---|---|---|---|---|---|---|
| 18 | 0.823 | 20.9 | 16 | 2.3 | 15 / 20 | 15 |
| 20 | 0.519 | 33.3 | 11 | 1.5 | 10 / 14 | 9 |
| 22 | 0.327 | 52.9 | 7 | 0.92 | 8.0 / 11 | 7 |
| 24 | 0.205 | 84.2 | 3.5 | 0.577 | 5.0 / 6.2 | — |
| 26 | 0.128 | 133.9 | 2.2 | 0.361 | 4.0 / 4.6 | — |

PowerStream attributes its table to the "Handbook of Electronic Tables and Formulas" and says the chassis column is "meant for wiring in air, and not in a bundle" and is "just a rule of thumb" ([PowerStream](https://www.powerstream.com/Wire_Size.htm)). That column should carry its provenance and never be used for a bundle. UL1007 is 300 V and 80 °C, UL1569 105 °C, and UL1015 600 V and 105 °C ([IEWC B-10](https://media.iewc.com/PublicAssets/SpecificationSheets/B-10_1007-1015-1061.pdf)). UL publishes no ampacity for styles. Remington files UL1007 under 105 °C, which conflicts with IEWC's 80 °C.

## Terminals and connectors: the rating belongs to the terminal at a stated section

| Part | Rated | Wire | Other | Source (label) |
|---|---|---|---|---|
| Phoenix AI 0,5-8 WH S1 (1200104) ferrule | **no current stated** | ≤ 0.5 mm², AWG 20 | strip 11, sleeve 14, contact 8, 105 °C permanent | [maker PDF](https://www.phoenixcontact.com/us/products/1200104/pdf) |
| Phoenix PT 2,5 (3209510), push-in | 24 A "at 2.5 mm²"; 30 A with 4 mm² rigid; bridged 19 A | 0.14–4 mm²; ferrule 0.14–2.5 | 800 V, w 5.2, h 48.6, strip 8–10 | [maker PDF](https://www.phoenixcontact.com/us/products/3209510/pdf) |
| Phoenix UT 2,5 (3044076), screw | 24 A; 32 A at 4 mm² | 0.14–4 mm²; ferrule 0.14–2.5 | 1000 V, w 5.2, h 47.7, 0.5–0.6 N·m, strip 9 | [maker PDF](https://www.phoenixcontact.com/us/products/3044076/pdf) |
| WAGO 221-413 | 32 A | 0.2–4 mm² (fine 0.14–4), 24–12 AWG | 450 V, strip 11, 18.7 x 8.3 x 18.6, T85 | [datasheet mirror](https://www.rlocman.es/datasheet/data.html?di=537183), [wago.com](https://www.wago.com/global/installation-terminal-blocks/compact-splicing-connector/p/221-413) |
| KEFA KF301-5.0 PCB screw | 16 A, 300 V | 1.5 mm², 14–22 AWG | pitch 5.00 (sold as 5.08) | [HQonline](https://www.hqonline.com/product-detail/terminal-blocks-kefa-kf301-5-0-2p-2500233995) (distributor) |
| BlockMaster 5.08 pluggable | 15 A, 300 V | 12–30 AWG | 3.5 lb-in | [maker PDF](https://www.ickey.cn/static-pf/datasheet/06/ba/3b10/06/623fe928bee2a25826fbf13172c1fd13.pdf) |
| Degson DG381A-3.5 | IEC 10 A / 130 V; UL 12 A / 300 V | 0.2–1.0 mm², 26–16 AWG | strip 6, 0.2 N·m | [maker page](https://de.degson.com/content/details_552_1358196.html) |
| JST VH, 3.96 mm | 10 A with AWG 16 (standard header); 7 A with AWG 18 (shrouded) | AWG 22–16, insulation 1.7–3.0 | 250 V, −40…+105 °C including rise | [JST eVH](https://www.mouser.lt/datasheet/3/1070/1/eVH.pdf) |
| Molex Mini-Fit Jr. | 13 A max per circuit with 45750 Plus HCS terminals on 16 AWG; derating "see PS-45750-001" | 5556: 18–24 AWG, 16 AWG variant | per-circuit-count table not reached | [Molex 39-01-2180](https://www.farnell.com/datasheets/1881413.pdf), [Molex 39012186](https://docs.rs-online.com/16ba/A700000015080262.pdf) |
| XT60 (genuine AMASS) | 30 A continuous (4 h), 60 A for 1 min, on 12 AWG | 12 AWG | XT30: "15A" in a title only | [Holybro](https://docs.holybro.com/power-module-and-pdb/power-module/connector-and-wire-rating), [probots](https://probots.co.in/amass-xt30pw-f-female-2pin-high-power-polarised-connector-15a.html) (snippet) |
| GX12-4 | 5 A, 250 VAC / 300 VDC, ≤ 5 mΩ | — | 12 mm mounting | [Olimex PDF](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/5560/Olimex%20-%20CONNECTOR-GX12-4.pdf) |
| GX16-4 | page now says "20A /220V" | — | ~45 mm long, 16 mm thread | [Olimex](https://www.olimex.com/Products/Components/Connectors/CONNECTOR-GX16-4/) |

Phoenix states each terminal's current at a named conductor section (24 A "at 2.5 mm²", 30 A "with 4 mm²"), and its ferrule page gives none. A path's rating is therefore the minimum of the terminal at that section and the conductor, and the ferrule adds a fit window (≤ 0.5 mm², 11 mm strip) but no current. No Phoenix sentence says this outright, so it is an inference. JST gives no derating by circuit count for VH, only "Do not branch in parallel current which exceeds the rated current." Molex sends readers to PS-45750-001, which was not reached. On the router's paths, the stepper phases at 2.8 A use **93 %** of JST XH's 3 A, the binding link on that path, The spindle at 10.4 A fits a KF301 (16 A) or a PT/UT 2,5 (24 A), but it exceeds JST VH's 10 A, so VH is out for the spindle (derived).

## Fuses: 75 % of rating, and glass fuses have no DC rating

Littelfuse says "fuses be operated at no more than 75 % of the nominal current rating" at 25 °C, with ambient effects on top. For pulses it gives waveform I²t ≤ 20 % of nominal melting I²t (22 % for 100,000 pulses, 38 % for 1,000), and Slo-Blo types for start-up pulses ([Fuseology guide](https://info.littelfuse.com/hubfs/Fuseology%20Design%20Guide.pdf)). That is 1/0.75 = **1.33 x continuous** (derived), slightly above the 1.25 x of the question. The 5 x 20 mm time-lag 218 series covers 0.032–16 A at 250 V, breaks 35–100 A at 250 VAC, and opens at 210 % within 120 s, but it **lists no DC rating** ([Littelfuse 218, 2025-04-09](https://littelfuse.com/%7E/media/electronics/datasheets/fuses/littelfuse_fuse_218_datasheet.pdf.pdf)). It suits the AC primary: the LRS-350-48 draws 6.8 A at 115 VAC, which gives ≥ 9.1 A, so a 10 A time-lag fuse (derived; the supply's 60 A inrush is about 6x that). It does not suit the 48 V spindle branch, where 10.4 A x 1.33 = 13.9 A asks for a 15 A **DC-rated** fuse. No DC fuse was sourced. Every Mean Well supply here already has overload protection (105–150 %), so a fuse on its output protects the wire, not the supply.

## Budget: sum supply currents, keep 20–30 % back, and give the spindle its own rail

| Rule | Figure | Source (label) |
|---|---|---|
| Load an AC/DC supply to | 70 % | [Mean Well FAQ Q30](https://www.meanwell.com/es/qa.aspx?c=10) (maker) |
| Headroom | "at least 10% to 20%" | [Jameco](https://www.jameco.com/Jameco/content/high-wattage-power-supply-selection.html) (reseller) |
| Paralleled supplies | ≤ ~90 % of the total, ΔV < 0.2 V, no reverse-current protection | [Mean Well FAQ Q8](https://www.meanwell.com/es/qa.aspx?c=10) |
| Brushed DC start | locked-rotor current "6-10x the nominal running current" | [Industrial Monitor Direct](https://industrialmonitordirect.com/blogs/knowledgebase/sizing-24v-dc-power-supplies-for-brushed-dc-motor-loads) (vendor blog) |
| Stepper supply current | ≤ 0.67 x phase (Gecko); 0.5–0.7 x (Leadshine) | see the driver table |

Applied to the router (all derived): the 48 V loads are a 500 W spindle and 270 W of steppers at Gecko's ceiling, **770 W**. At Mean Well's 70 % that wants 1100 W, and with 20 % headroom 924 W, so neither LRS-600 nor SE-600 serves one rail. Split, the steppers on an LRS-350-48 run at 270/350 = 77 %, a little over 70 %, and at the more realistic 42 W of standstill copper loss plus driver losses they sit far below it. The spindle goes on its kit supply, or on an RSP-500-48 for its constant-current start. The DLC32 goes on 24 V. Simultaneity needs no diversity factor for three axes moving together, since the 67 % ceiling already is the all-running case. The spindle's start current is the open item, because a soft-start PWM controller limits it and no listing gives the limit.

## What a part row should hold

A supply row: V, A, W, efficiency, overload % and mode (hiccup, latch or constant current), peak % and duration, inrush, AC input current, outline, thread callouts, and the derating curve as (°C, %) points, labelled "not sourced" until read off the graphic. A load row: supply-side current at the rail voltage, with its rule (`0.67 x phase`, Gecko) or nameplate, and its start multiple where known. A path: terminal, ferrule, conductor and connector, each with a rating at a stated section and temperature. The check takes the minimum after ambient and core-count factors and reports the binding link. The spindle row needs its winding voltage.
