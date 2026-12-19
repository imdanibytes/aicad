# Power, supplies, spindle control and current ratings: raw notes (electrical parts milestone)

Scope: sourced numbers for a power budget (supply sized from its loads), the spindle speed controller, and current ratings end to end (terminal, conductor, connector) for examples/router: three NEMA 23 23HS22-2804S at 2.8 A on 48 V drivers, a 52 mm 500 W 48 V DC spindle (DC52_500W, 10.4 A derived), an MKS DLC32. Retrieved 2026-10-23.

How to read the labels. "Maker PDF" means the maker's file was opened through WebFetch (its text extraction; drawings come out as unlabelled numbers and curves as axis ticks only). "Maker copy" means a maker's document hosted by a third party (chipdip, Shopify CDN, a university mirror); the document's own header names the maker. "Reseller" is a shop or distributor page. "Snippet" is a search-result title only. "Derived" is my arithmetic.

Access. curl through the session proxy is refused (403 at CONNECT) for every host tried: meanwell.com, mouser, digikey, farnell, leadshine, geckodrive, igus, phoenixcontact, wago, jst, molex, orientalmotor, littelfuse, tme, amazon, aliexpress, stepperonline. WebFetch reaches meanwell.com, phoenixcontact.com, leadshine.com, littelfuse.com, info.littelfuse.com and github.com; wago.com served only its meta description; walmart.com and varton.ru failed. No browser tools used.

## 1. Mean Well supplies

### LRS-350, [maker PDF LRS-350-SPEC 2025-09-12](https://www.meanwell.com/Upload/PDF/LRS-350/LRS-350-SPEC.PDF)
- LRS-350-24: 14.6 A, 350.4 W, adj 21.6–28.8 V, ripple 150 mVp-p, eff 88 % typ.
- LRS-350-48: 7.3 A, 350.4 W, adj 43.2–52.8 V, ripple 200 mVp-p, eff 89 % typ. (fetch warned the efficiency row is unlabelled; mapping by column position).
- Overload 110–140 % rated power. Fetch read 24 V "hiccup, auto-recovery" vs 48 V "shut down and latch off, re-power to recover"; unsure whether that split is real or a column misread.
- Note 7: "150% peak load capability is built in for up to 1 second for 12~48V"; longer than 1 s goes to hiccup.
- AC input current typ 6.8 A / 115 VAC, 3.4 A / 230 VAC. Inrush typ 60 A at both 115 and 230 VAC. Leakage < 2 mA / 240 VAC.
- Withstand I/P-O/P 3.75 kVAC, I/P-FG 2 kVAC, O/P-FG 0.5 kVAC.
- Working temp −25 to +70 °C "(Refer to Derating Curve)". Curve is a graphic: only axis ticks came through (load 20–100 %, temp −25…70 °C, horizontal mounting). Values NOT recovered. Altitude: 5 °C/1000 m above 2000 m.
- Size 215 x 115 x 30 mm (case 207A, ±1). Drawing callouts unlabelled: 115, 50, 47.45, 135, 9.5, 8, 36.7, 32.5, 12.5, 30, 150, 32.5, 150, 215, 15, 16, 6.9, 12.8, 6.5, 6.5, 2. Threads "4-M4 (Both Sides) L=5mm" and "4-M4 L=3mm".
- Derived reading of the callouts (from the fetch's own inference, not labelled): 32.5 + 150 + 32.5 = 215 along the length; 32.5 + 50 + 32.5 = 115 across. So bottom holes likely on a 150 x 50 rectangle, centred. Unverified.
- Terminals: 9-position barrier strip: 1 AC/L, 2 AC/N, 3 FG, 4–6 −V, 7–9 +V. No pitch, wire range or torque in the spec.
- Also seen: [maker copy 2014-11-17 on chipdip](https://static.chipdip.ru/lib/163/DOC045163476.pdf), same pin table; no wire range; points to meanwell installation search.
- [Arrow conversion of the spec](https://static6.arrow.com/aropdfconversion/75b4482273cfbaa4672b1efa23cd06e9dbf3eec3/lrs350spec.pdf): same callouts, no curve values.

### LRS-600, [maker PDF LRS-600-SPEC 2025-09-12](https://www.meanwell.com/Upload/PDF/LRS-600/LRS-600-SPEC.PDF)
- LRS-600-24: 25 A, 600 W, eff 91 %. LRS-600-48: 12.5 A, 600 W, eff 92 %, adj 45.6–52.8 V, OVP 55.2–64.8 V.
- Overload "105 ~ 150% rated output power". No peak-duration note captured.
- AC current typ 12 A / 115 VAC, 7.5 A / 230 VAC (fetch flags column ambiguity). Inrush typ 35 A / 115 VAC, 60 A / 230 VAC.
- 225 x 124 x 41 mm. Threads "8-M4(Both Sides) L=6mm", "4-M4 L=3mm".
- Fan, temperature controlled: "RTH3≧50℃ FAN ON, ≦40℃ FAN OFF".
- −20 to +65 °C (derating curve, graphic). Note 8: derating "may be needed under low input voltages". Note 9: "4min(Typ.) of cold down time is required before restart" after protection.

### RSP-500, [maker PDF RSP-500-SPEC 2025-09-26](https://www.meanwell.com/Upload/PDF/RSP-500/RSP-500-SPEC.PDF)
- RSP-500-24: 21 A, 504 W, eff 88 %. RSP-500-48: 10.5 A, 504 W, eff 89.5 %.
- Overload 105–130 %, "Constant current limiting", auto-recovery. OVP 48 V: 58.4–68 V (garbled, inferred).
- Inrush typ 20 A / 115 VAC, 40 A / 230 VAC. AC current pairs 5.3/2.65 A and 4.2/2.1 A seen without clear mapping.
- 230 x 127 x 40.5 mm. Threads "4-M4(Both Sides) L=5mm", "5-M4 L=4mm" (unclear). Terminal blocks TB1, TB2; CN100 = HRS DF11-04DP-2DS. Fan on/off 12–48 V models.
- −30 to +70 °C, derating curve graphic.
- Constant-current limiting is what Mean Well's own FAQ recommends for motor loads (see §7), so RSP is the friendlier choice for a brushed spindle start than LRS (hiccup/latch).

### SE-600, [maker PDF SE-600-SPEC 2024-09-30](https://www.meanwell.com/Upload/PDF/SE-600/SE-600-SPEC.PDF)
- SE-600-24: 25 A, 600 W, eff 87 %. SE-600-48: 12.5 A, 600 W, eff 88 %.
- Overload 105–125 %, "Shut down o/p voltage, re-power on to recover".
- AC current 12 A / 115, 7.5 A / 230. Inrush 30 A / 115, 60 A / 230.
- 247 x 127 x 63.5 mm. "4-M3 L=4". RS connector CN4 "JST B-XH or equivalent". −20 to +60 °C.
- UHP not fetched (time). Derating curves for all four: graphic only, values not recovered.

## 2. Spindle and speed controller

### Kit listings (all reseller, unbranded)
- [Tindie topdirect2023 kit](https://tindie.com/products/topdirect2023/cnc-spindle-motor-kit-500w-spindel-power-supply) (retired): spindle "Power:500W", "work Voltage:100V DC", "Speed:3000-12000rpm", "Maximum Torque:0.55Nm", runout 0.03–0.05 mm, ER11, 52 mm clamp. Supply "Input:AC220V /110v ± 10%", "Adapter power:500W", "with mach 3 funtion". No output range, current, size.
- [VXB 0–100 V PWM supply for 500 W brushed spindle](https://vxb.com/products/0-to-100v-dc-pwm-power-supply-for-500w-brushed-spi): input 110–240 VAC; "Output: 0-100V DC, up to 6A"; "manual potentiometer or MACH3 0-10V input"; soft-start PWM. No dimensions.
- Snippet titles only: [Walmart](https://www.walmart.com/ip/12592002249) and [ManoMano](https://www.manomano.fr/p/52mm-spindle-motor-er11-collet-air-cooled-cnc-motor-for-milling-engraving-machine-dc48v-500w-12000rpm-600mnm-black-218665594): "52mm Spindle with ER11 Collet, 500W, DC48V, 12000RPM, 600mN.m". Walmart page failed to load.
- [Maker Forums 2017](https://forum.makerforums.info/t/help-needed-chinese-500w-spindle-rpm-does-not-reach-high-end-limit-i-have/5110): Banggood 500 W kit rated 5500–12000 rpm; poster swapped in a 48 V supply and a PWM controller and could not exceed ~5000 rpm. Consistent with a 100 V-wound motor run at 48 V (my inference: brushed DC speed ∝ voltage, 12000 x 48/100 ≈ 5800 rpm, derived).
- [V1E forum 2020](https://forum.v1e.com/t/500-air-cooled-spindle-speed-control/19330): kits on Amazon with "a 0-10v input".
- No listing gives no-load or loaded current for the motor. 10.4 A = 500 W / 48 V is aicad's derived figure; for the 100 V version it is 5 A (500/100), and the VXB supply's "up to 6A" fits that.

### Standalone PWM DC motor controller (10–50 V, "60 A", 15 kHz)
- [uelectronics (MX reseller)](https://uelectronics.com/producto/controlador-de-velocidad-motor-dc-10-50v-60a-pwm-hho-rc/): 10–50 VDC, 60 A max, 15 kHz, duty 5–100 %, 120 x 90 x 35 mm, 308 g, standby 0.04 A, not reversible.
- [Gotronik (PL reseller)](https://www.gotronik.pl/modul-sterownika-pwm-regulator-predkosci-silnika-dc-10-50v-60a-3000w-kartapdf-10701.html): 10–50 V, "prąd znamionowy: 40A", "prąd maksymalny (chwilowy): 60A", 15 kHz, 122 x 87 x 32 mm.
- [Motion Dynamics (AU reseller)](https://www.motiondynamics.com.au/dc-10-50-v-60-a-pwm-motor-speed-controller.html): 10–50 V, "up to 60A continuous", 15 kHz; with case 145/125 x 91 x 41 mm, PCB 122 x 87 x 32 mm; 0.380 kg; external pot on 19 cm lead.
- None states a PWM/0–10 V control input; pot only. 50 V max input vs a 48 V supply adjustable to 52.8 V (LRS-350-48 range): a supply trimmed high exceeds the controller (derived).
- [SainSmart 12–40 V 10 A](https://sainsmart.com/products/sainsmart-dc-12v-40v-400w-10a-adjustable-dc-motor-speed-controller-pwm-controller): not fetched; 40 V max rules it out for 48 V.

## 3. Stepper drivers and supply current

- [Leadshine DM556 manual v1.0, 2009 (maker copy, Shopify CDN)](https://cdn.shopify.com/s/files/1/0250/8347/8109/files/DM556.pdf): supply 20/36/45 VDC min/typ/max in the table, "+20 ~ +50VDC" elsewhere (internal conflict). 0.5–5.6 A peak, 4.0 A RMS. 280 g. Unregulated preferred; "one may use a power supply of lower current rating than that of motor (typically 50%～70% of motor current)", "two 3A motors can be well supplied by one power supply of 4A rating". Regulated: oversize, "using 4A supply for 3A motor-Driver operation". Do not daisy-chain supply pins. Idle current 60 % → heating ~36 % (I²R). Mount vertically. No outline numbers in the text.
- [Leadshine DM332E manual rev 1.0, 2016-12 (maker PDF, leadshine.com)](https://www.leadshine.com/upfiles/downloads/50e6793463cb20cb8af41a6cab207935_1689325908145.pdf): same supply rule verbatim (50–70 %, two 3 A motors on 4 A; regulated: OVERSIZE).
- [StepperOnline DM556T manual ©2017 (copy on robu.in)](https://aws.robu.in/wp-content/uploads/2021/12/DM556T.pdf): 20–50 VDC (24–48 typ), 1.8–5.6 A peak, 4.0 A RMS, ~300 g, same 50–70 % rule, operating 0–50 °C, keep < 60 °C. No outline in text.
- [Leadshine DM556 Specification (Shopify CDN)](https://cdn.shopify.com/s/files/1/0250/8347/8109/files/DM556_Specification.pdf?2867): 20–50 VDC, 0.5–5.6 A; no outline.
- Ozrobotics listing now 404s; its sidebar shows StepperOnline DM556T 1.8–5.6 A 20–50 VDC and DM542T 1.0–4.5 A 18–50 VDC (reseller). aicad's OZ_LEAD source URL is dead (was live for W1).
- [Geckodrive G201X manual rev 5, 2010-09-13 (maker copy, logosfoundation.org)](https://www.logosfoundation.org/instrum_gwr/bug/datasheets/G201X_Motor_Drive.pdf): 18–80 VDC; supply V 4–25x motor rated V (another section says 4–20x); "32 * (√mH inductance) = Power Supply Voltage"; max supply current 67 % of motor phase current; dissipation 1–13 W for 0–7 A; 63.5 x 63.5 x 21.5 mm.
- Motor: [eBay listing, cncmotorseller, 23HE22-2804S (OMC)](https://www.ebay.de/itm/315166636608): 2.8 A, 0.9 Ω ±10 %, 1.26 N·m. Inductance not listed. (Reseller; 23HE22 vs 23HS22 naming.)
- Derived: copper loss at standstill, both phases at 2.8 A: 2 x 2.8² x 0.9 = 14.1 W per motor. Gecko ceiling: 0.67 x 2.8 = 1.88 A per motor at 48 V = 90 W per motor, 270 W for three. Leadshine unregulated 50–70 %: 1.4–2.0 A each.
- Gecko 32√L with L unknown; for a typical 2.5 mH NEMA 23 (assumption, not sourced) 32√2.5 ≈ 51 V (derived).
- Oriental Motor: not reached (curl 403; no WebFetch attempt made).

## 4. Wire ampacity

### IEC 60204-1 Table 6 (via others; standard not readable)
- [VDE Verlag preview of DIN EN 60204-1:2019-06](https://www.vde-verlag.de/previewpdf/70100523.pdf): TOC confirms "Tabelle 6 – Beispiel für die Strombelastbarkeit (Iz) von PVC-isolierten Kupferleitern", "Tabelle D.1 – Korrekturfaktoren", "Tabelle D.2 – Reduktionsfaktoren von Iz bei Häufung", "Tabelle D.3 – Reduktionsfaktoren von Iz für mehradrige Leitungen bis zu 10 mm²". No values.
- [Kollmorgen, citing EN 60204-1](https://www.kollmorgen.com/content/strombelastbarkeit-0): 40 °C, PVC, Cu, multi-wire, unmoved. A by mm²: 0.75: E 10.4, B2 8.5, B2 two cables 6.8. 1.0: 12.4, 10.1, 8.08. 1.5: 16.1, 13.1, 10.48. 2.5: 22, 17.4, 13.92. 4: 30, 23. Ambient factors 30 °C 1.15, 35 1.08, 40 1.00, 45 0.91, 50 0.82, 55 0.71, 60 0.58. Two cables in a duct x 0.8. "approximate and strongly simplified". B1 and C not given.
- [Beckhoff AX5000 doc](https://infosys.beckhoff.com/content/1031/ax5000_system_doku_hw2/3398567307.html): cites EN 60204-1:2006 Table 6, D.1.2, D.1; no values.
- B1/C columns and any sub-0.75 mm² rows: NOT sourced.

### DIN VDE 0298-4-style tables (30 °C)
- [Undated German catalogue page X 28, 2008-02-08 (DESY mirror)](https://www.zeuthen.desy.de/~sulanke/Projects/CTA/Dig_trigger/NectarCam/connectors/max_current_vs_mm2.pdf): based on DIN VDE 0298-4 / 0100-430, ≤ 30 °C. Gruppe 1/2/3: 0.14: 2/2/3.5; 0.25: 4/4.5/6; 0.34: 6/6/9; 0.5: 9/9/12; 0.75: 12/12/15; 1: 15/15/19; 1.5: 18/18/24; 2.5: 26/26/32. Publisher not named.
- [Bayka, flexible cables](https://www.bayka.de/wp-content/uploads/2022/11/current-carrying-capacity-flexible-copper-cables-and-wires.pdf): VDE 0298-4 Table 11 values 0.75: 15…12, 1: 19…15, 1.5: 24…18, 2.5: 32…26 (columns unlabelled in the fetch). Table 26 multicore factors (≤ 10 mm²): 5 cores 0.75, 7 0.65, 10 0.55, 14 0.50, 19 0.45, 24 0.40, 40 0.35, 61 0.30.

### igus chainflex (per-datasheet "Electrical values (resistance & max. load)", 30 °C)
- [CF5 datasheet 2015-02-04 (maker copy, chipdip)](https://static.chipdip.ru/lib/237/DOC028237898.pdf) (PVC): 0.25: 5, 0.34: 7, 0.5: 10, 0.75: 12, 1.0: 15, 1.5: 18, 2.5: 26 A. "following DIN EN 50289-1-2 DIN VDE 0298-4".
- [CF130.UL datasheet 2014-05-10 (maker copy, chipdip)](https://static.chipdip.ru/lib/158/DOC011158721.pdf): 0.25: 5, 0.34: 7, 0.5: 10, 0.75: 14, 1.0: 17, 1.5: 21 A. Basis DIN IEC 60344 and VDE 0298-4.
- [CF30 datasheet 2014-11-12 (RS copy)](https://nonprod.docs.rs-online.com/b48c/0900766b8142e787.pdf): 1.5: 21, 2.5: 30 A.
- Both: "depends on factors such as the individual environmental conditions and the type of installation". No grouping factors on the datasheets.
- [igus blog, Rössel 2020-09-07](https://blog.igus.eu/?p=16450): values in the chainflex catalogue appendix; they "account for mechanical stresses in an energy chain" (fetch paraphrase), cites VDE 0298-4. Table itself not on the blog.
- The 2012 catalogue aicad already cites (chipdip DOC027505847) has NO current table.
- CF9/CF10: not fetched; datasheets likely carry the same table.

### AWG
- [PowerStream wire table](https://www.powerstream.com/Wire_Size.htm): AWG 18: 1.024 mm, 0.823 mm², 20.94 Ω/km, chassis 16 A, transmission 2.3 A. 20: 0.813, 0.519, 33.29, 11, 1.5. 22: 0.645, 0.327, 52.94, 7, 0.92. 24: 0.511, 0.205, 84.20, 3.5, 0.577. 26: 0.404, 0.128, 133.86, 2.2, 0.361. Source "Handbook of Electronic Tables and Formulas"; chassis column "meant for wiring in air, and not in a bundle"; "just a rule of thumb".
- [Remington Industries ampacity charts rev 0](https://www.remingtonindustries.com/content/Remington%20Copper%20Hook-Up%20Wire%20Ampacity%20Charts.pdf): single conductor free air, 30 °C; 80 / 105 °C columns: 18: 15 / 20; 20: 10 / 14; 22: 8.0 / 11; 24: 5.0 / 6.2; 26: 4.0 / 4.6. 2–3 conductors in raceway/cable, 105 °C: 18: 15, 20: 9, 22: 7. Bundle factors 4–6: 0.80, 7–9: 0.70, 10–20: 0.50, 21–30: 0.45, 31–40: 0.40, 41+: 0.35. Ambient e.g. 105 °C insulation at 41–45 °C: 0.93.
- [IEWC spec sheet B-10](https://media.iewc.com/PublicAssets/SpecificationSheets/B-10_1007-1015-1061.pdf): UL1007 300 V 80 °C (UL1569 105 °C); UL1015 600 V 105 °C. No amps. (Remington's note puts UL1007 at 105 °C: conflict; 1007 is commonly dual-rated, [AWC](https://awcwire.com/allied-university/informatic/ul-1007-dual-ratings) not opened.) IEWC OD table columns as extracted look swapped (UL1007 thicker than UL1015, which is backwards given 0.016" vs 0.031" walls); not used.

## 5. Terminals and connectors

- [Phoenix AI 0,5-8 WH S1 (1200104), maker PDF](https://www.phoenixcontact.com/us/products/1200104/pdf): max 0.5 mm², AWG 20, strip 11 mm, sleeve 14, contact 8, Ø 1.1, wall 0.15, 105 °C permanent, 120 °C short. No current rating stated. (aicad's PHOENIX_AI notes "not opened": now opened.)
- [Phoenix PT 2,5 (3209510), maker PDF](https://www.phoenixcontact.com/us/products/3209510/pdf): push-in; nominal 24 A "at 2.5 mm²"; 800 V; 0.14–4 mm² (AWG 26–12); ferrule 0.14–2.5; strip 8–10; width 5.2, height 48.6, depth 35.3 (NS 35/7,5: 36.8); max load current 30 A with 4 mm² rigid; bridge 19 A.
- [Phoenix UT 2,5 (3044076), maker PDF](https://www.phoenixcontact.com/us/products/3044076/pdf): screw; nominal 24 A; 1000 V; rated cross section 2.5 mm² (page says "AWG 12", likely wrong: 2.5 mm² ≈ AWG 14); 0.14–4 mm²; ferrule 0.14–2.5; strip 9; width 5.2, height 47.7, depth 46.9; 0.5–0.6 Nm; max load 32 A at 4 mm².
- Rating rule: Phoenix states the terminal's current "at 2.5 mm²" and "with 4 mm²": the terminal's current is tied to the conductor in it; the ferrule page carries none, so the ferrule takes the terminal's and the conductor's lower figure (inference, no Phoenix sentence found saying so).
- [WAGO 221-413 via rlocman datasheet mirror](https://www.rlocman.es/datasheet/data.html?di=537183): 32 A, 450 V, 4 kV; solid/stranded 0.2–4 mm², fine-stranded 0.14–4 (24–12 AWG); strip 11; 18.7 x 8.3 x 18.6 mm. [wago.com meta](https://www.wago.com/global/installation-terminal-blocks/compact-splicing-connector/p/221-413): "max. 4 mm²", T85.
- [KEFA KF301-5.0-2P at HQonline (distributor)](https://www.hqonline.com/product-detail/terminal-blocks-kefa-kf301-5-0-2p-2500233995): pitch 5.00 mm (KF301 often sold as 5.08), 16 A, 300 V, 1.5 mm², 14–22 AWG, 10 x 7.6 x 10.
- [BlockMaster 5.08 mm pluggable (maker PDF via ickey)](https://www.ickey.cn/static-pf/datasheet/06/ba/3b10/06/623fe928bee2a25826fbf13172c1fd13.pdf): 15 A, 300 V, 12–30 AWG, 3.5 lb-in.
- [Degson DG381A-3.5 (maker page)](https://de.degson.com/content/details_552_1358196.html): 3.5 mm, IEC 10 A / 130 V, UL 12 A / 300 V, 0.2–1.0 mm², 26–16 AWG, strip 6, 0.2 N·m.
- [JST eVH (maker PDF via Mouser)](https://www.mouser.lt/datasheet/3/1070/1/eVH.pdf): 3.96 mm; 10 A AC/DC with AWG 16 on standard header; 7 A with AWG 18 on shrouded header; 250 V; AWG 22–16, insulation 1.7–3.0; −40…+105 °C incl. temperature rise. No circuit-count derating; "Do not branch in parallel current which exceeds the rated current."
- Molex Mini-Fit Jr: [Molex part page 39-01-2180 (2015, Farnell copy)](https://www.farnell.com/datasheets/1881413.pdf) and [39012186 (2025, RS copy)](https://docs.rs-online.com/16ba/A700000015080262.pdf): "13A max. per circuit when header is mated to a receptacle loaded with 45750 series terminals crimped to 16 AWG wire"; derating in PS-45750-001 (not reached). Standard 5556 per-circuit-count table: NOT sourced. [Misumi 5556](https://my.misumi-ec.com/vona2/detail/222000610193/): 13.0 A max, AWG 18–24 (5556T), 16 (5556T3).
- XT60: [Holybro docs](https://docs.holybro.com/power-module-and-pdb/power-module/connector-and-wire-rating): genuine AMASS 30 A continuous (4 h), 60 A burst (1 min) with 12 AWG. XT30 not found (snippet: [probots XT30 15A](https://probots.co.in/amass-xt30pw-f-female-2pin-high-power-polarised-connector-15a.html)).
- GX16: [Olimex CONNECTOR-GX16-4](https://www.olimex.com/Products/Components/Connectors/CONNECTOR-GX16-4/) now reads "Rated Voltage/Current: 20A /220V", 4 pin, ~45 mm long, 16 mm thread. aicad's GX16_TYPICAL quotes the same URL for 5 A. CONFLICT.
- GX12: [Olimex CONNECTOR-GX12-4 PDF (DigiKey)](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/5560/Olimex%20-%20CONNECTOR-GX12-4.pdf): 5 A, 250 VAC / 300 VDC, ≤ 5 mΩ, 12 mm mounting. Snippet: [ubuy](https://www.ubuy.com.ph/product/QJLVGXMIW-5pcs-gx12-gx16-gx20-aviation-plug-2-3-4-5-6-7-pin-male-and-female-set-5a-7a-125v-cable-connectors-16m-socket-m12-power-joint-gx20-5pcs-6p) "5a 7a 125v".

## 6. Fuses
- [Littelfuse Fuseology Design Guide](https://info.littelfuse.com/hubfs/Fuseology%20Design%20Guide.pdf): "fuses be operated at no more than 75 % of the nominal current rating"; "derated 25% for operation at 25 ºC to avoid nuisance opening"; ambient effects in addition. Pulse: waveform I²t ≤ 20 % of nominal melting I²t; 100,000 pulses 22 %, 1,000 pulses 38 %, 10 s between. Slo-Blo for start-up pulses. A fuse may be used below its voltage rating.
- [Littelfuse 218 datasheet rev 2025-04-09](https://littelfuse.com/%7E/media/electronics/datasheets/fuses/littelfuse_fuse_218_datasheet.pdf.pdf): 5x20 time-lag glass, 0.032–16 A, 250 V, breaking 35–100 A at 250 VAC (4–16 A: 40–100 A), NO DC rating. 150 %: ≥ 60 min (≤ 6.3 A), ≥ 30 min (8–16 A); 210 %: ≤ 120 s; 275 %: 0.6–10 s; 400 %: 0.15–3 s; 1000 %: 20–300 ms (0.125–6.3 A).
- Derived: 1/0.75 = 1.33 x continuous. Spindle 10.4 A → ≥ 13.9 A → 15 A or 16 A. LRS-350-48 primary at 115 VAC: 6.8 A → ≥ 9.1 A → 10 A time-lag (the 60 A inrush is ~6–9x).
- DC fuse for the 48 V side: not sourced (218 has no DC rating).

## 7. Budget guidance
- [Mean Well FAQ](https://www.meanwell.com/es/qa.aspx?c=10): Q30 "Most of the AC/DC power supply are suggested to use at 70% load". Q8 parallel: total ≤ ~90 % of rated total, no reverse-current protection, ΔV < 0.2 V, ≤ 4–6 units. Q9: motors/lamps/capacitive loads → "high output surge current"; use "S.P.S. with constant current limiting protection".
- [Jameco guide](https://www.jameco.com/Jameco/content/high-wattage-power-supply-selection.html): "at least 10% to 20% headroom"; not at 100 %; suggests running near half rating.
- [Industrial Monitor Direct KB (vendor blog)](https://industrialmonitordirect.com/blogs/knowledgebase/sizing-24v-dc-power-supplies-for-brushed-dc-motor-loads): brushed DC LRA "6-10x the nominal running current"; inrush "approximately 10x nominal"; disclaims engineering advice.
- MKS DLC32: [makerbase GitHub README](https://github.com/makerbase-mks/MKS-DLC32): input "DC 12V or 24V"; board size/holes same as MKS DLC. So the 48 V rail cannot feed the board; it needs its own 24 V (or 12 V) supply or a buck converter (derived).

## Derived router budget (my arithmetic)
- Spindle: 500 W at 48 V = 10.4 A (if 48 V-wound; 5 A if 100 V-wound).
- Steppers, three: ceiling 3 x 0.67 x 2.8 A x 48 V = 270 W (Gecko); Leadshine 50–70 %: 202–282 W; standstill copper 3 x 14.1 = 42 W + driver loss (Gecko up to 13 W each at 7 A; DM556 unknown).
- 48 V sum, ceiling: 500 + 270 = 770 W. At Mean Well's 70 %: 1100 W of supply. At Jameco's 20 %: 924 W.
- Split option: spindle on its own supply (kit supply, or RSP-500-48 constant-current), steppers on LRS-350-48 (350 W ≥ 270 W ceiling: 77 % load; ≥ 70 % guidance marginally exceeded), board on 24 V.
- Conductors: spindle 10.4 A on chainflex CF5 0.75 mm² (12 A at 30 °C) leaves 15 % before any ambient or core-count factor; at 40 °C (Kollmorgen factor ratio 1.00/1.15 = 0.87) → 10.4 A: exactly the load. Two loaded cores in a 4-core cable: VDE Table 26 factor starts at 5 cores. So 1.0 mm² (15 A) or 1.5 mm² recommended.
- Stepper 2.8 A on 0.5 mm² CF (10 A) fine; on JST XH (3 A) 93 % of rating.
