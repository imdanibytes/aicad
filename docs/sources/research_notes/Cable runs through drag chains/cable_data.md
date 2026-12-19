# Cable catalog data for a desktop CNC router and a pen plotter (W1 cables)

Scope: the cables these two machines need (stepper, spindle DC/VFD, switch/probe, USB), chain-rated cable families (igus chainflex, LAPP ÖLFLEX FD / UNITRONIC FD, Helukabel) as catalog data (outer diameter by cores x cross-section, minimum bend radius in a chain and fixed, flex life, weight per metre), how a non-flex cable fails in a chain, the chain filling rules, motor lead lengths and the connectors at the ends.

Source quality note: the igus numbers below come from igus' own datasheets / catalog pages (hosted as PDFs on distributor sites: static.chipdip.ru mirrors of the igus datasheets dated 2014-2015, and an igus chainflex catalog extract dated 2012-06). Values drift between catalog editions (example: CF130.UL 4G0,5 is 6.5 mm / 60 kg/km in the 2012 catalog, 6.0 mm / 48 kg/km in the 2014 datasheet). Treat these as representative; current values live at igus.eu/chainflex. igus states its outer diameters are maximum values.

## 1. igus chainflex: outer diameter, weight, bend radius and dynamics by series

### Takeaway
A chain-rated cable's minimum bend radius in a chain is a multiple of its own outer diameter: 5 x d for the TPE families (CF9 unshielded, CF10 shielded), 6.8-7.5 x d for PVC CF5/CF6, 7.5-10 x d for the cheap PVC CF130.UL, rising with travel length, temperature and the number of strokes to guarantee. Fixed-installation radii are 3-5 x d. A 4-core 0.5 mm² chain cable is about 5.5-7 mm across and weighs 36-70 g/m.

### Cited Findings

Series overview (igus chainflex catalog 2012, "chainflex type" table; minimum bending radius moved [x d], temperature moved, v max unsupported / gliding, a max) — [igus chainflex catalog extract 2012-06 (mirror)](https://static.chipdip.ru/lib/505/DOC027505847.pdf):

| Series | Jacket | Shield | Min bend moved [x d] | Temp moved [°C] | v unsupported / gliding [m/s] | a max [m/s²] | igus class |
|---|---|---|---|---|---|---|---|
| CF130.UL | PVC | no | 7.5-10 | -5/+70 | 3 / 2 | 20 | 4.2.1 (medium load, travel ≤ 50 m, not oil-resistant) |
| CF140.UL | PVC | yes | 7.5-15 | -5/+70 | 3 / 2 | 20 | 4.2.1 |
| CF5 | PVC | no | 6.8-7.5 | -5/+70 | 10 / 5 | 80 | 5.3.2 (high load, ≤ 100 m, oil-resistant) |
| CF6 | PVC | yes | 6.8-7.5 | -5/+70 | 10 / 5 | 80 | 5.3.2 |
| CF170.D | PUR | no | 7.5-10 | -35/+80 | 3 / 2 | 20 | 4.1.3 |
| CF180 | PUR | yes | 7.5-15 | -35/+80 | 3 / 2 | 20 | 4.1.3 |
| CF77.UL.D | PUR | no | 6.8-7.5 | -35/+80 | 10 / 5 | 80 | 5.3.3 |
| CF78.UL | PUR | yes | 6.8-7.5 | -35/+80 | 10 / 5 | 80 | 5.3.3 |
| CF2 | PUR | yes | 5 | -20/+80 | 10 / 5 | 80 | 6.3.3 |
| CF9 | TPE | no | 5 | -35/+100 | 10 / 6 | 100 | 7.4.4 (maximum load, ≥ 400 m, oil-resistant) |
| CF10 | TPE | yes | 5 | -35/+100 | 10 / 6 | 100 | 7.4.4 |
| CF98 | TPE | no | 4 | -35/+90 | 10 / 6 | 100 | - |
| CF99 | TPE | yes | 4 | -35/+90 | 10 / 6 | 100 | - |

Fixed-installation minimum bend radius (same catalog): CF130.UL 5 x d (-20/+70 °C); CF140.UL 7.5 x d; CF5/CF6 4 x d; CF77.UL.D/CF78.UL/CF2 4 x d; CF9/CF10 3 x d — [igus catalog 2012 (mirror)](https://static.chipdip.ru/lib/505/DOC027505847.pdf).

Bend radius depends on travel, temperature and guaranteed strokes. CF5 datasheet (04 Feb 2015), min bend radius for e-chain use [x d], at +15/+60 °C: 6.8 (travel < 10 m) / 7.5 (≥ 10 m) for 5 million double strokes; 7.8 / 8.5 for 7.5 million; 8.8 / 9.5 for 10 million. At +5/+15 °C or +60/+70 °C: 7.5 / 10.0 (5 M), 8.5 / 11.0 (7.5 M), 9.5 / 12.0 (10 M). Fixed: 7.5 x d at -20..+5 °C, 6.8 x d at +5..+15 °C, 4.0 x d at +15..+60 °C, 6.8 x d at +60..+70 °C. Torsion ±90° per 1 m at the middle temperature range. Max 10 m/s unsupported, 5 m/s gliding, 80 m/s². Lab test: bend radius approx. 38-200 mm, travel 1-15 m, 2-4 million double strokes minimum, 0.5-2 m/s, 0.5-1.5 m/s² — [igus CF5 datasheet (mirror)](https://static.chipdip.ru/lib/237/DOC028237898.pdf).

CF130.UL datasheet (10 May 2014), +15/+60 °C: 7.5 / 10.0 x d (travel < 10 m / ≥ 10 m) for 5 M double strokes; 8.5 / 11.0 for 7.5 M; 9.5 / 12.0 for 10 M; outside that temperature band 10.0 / 12.5 up to 12.0 / 14.5. Fixed 5.0 x d (+15..+60 °C). v max 3 m/s unsupported, 2 m/s gliding; a max 20 m/s² — [igus CF130.UL datasheet (mirror)](https://static.chipdip.ru/lib/158/DOC011158721.pdf).

Special case in CF5, CF130.UL and CF9: the 7G1,5 and 7G2,5 cables need ≥ 17 x d when travel ≥ 5 m — [CF5 datasheet](https://static.chipdip.ru/lib/237/DOC028237898.pdf); [igus catalog 2012](https://static.chipdip.ru/lib/505/DOC027505847.pdf).

Delivery-program rows (part no., cores x mm², max outer diameter [mm], copper index [kg/km], weight [kg/km]). "G" = includes a green-yellow earth core, "x" = no earth core, "( )C" = overall shield.

CF5 (unshielded PVC; 2015 datasheet) — [igus CF5 datasheet](https://static.chipdip.ru/lib/237/DOC028237898.pdf):

| Part | Cores | OD [mm] | Cu [kg/km] | Weight [kg/km] |
|---|---|---|---|---|
| CF5.05.02 | 2x0,5 | 6.0 | 11 | 38 |
| CF5.05.03 | 3G0,5 | 6.0 | 16 | 42 |
| CF5.05.05 | 5G0,5 | 7.0 | 27 | 71 |
| CF5.05.07 | 7G0,5 | 8.0 | 38 | 80 |
| CF5.07.03 | 3G0,75 | 6.5 | 24 | 56 |
| CF5.07.04 | 4G0,75 | 7.0 | 33 | 68 |
| CF5.07.05 | 5G0,75 | 7.5 | 41 | 84 |
| CF5.10.03 | 3G1,0 | 6.5 | 32 | 57 |
| CF5.10.04 | 4G1,0 | 7.0 | 43 | 80 |
| CF5.15.03 | 3G1,5 | 7.5 | 48 | 77 |
| CF5.15.04 | 4G1,5 | 8.0 | 64 | 108 |
| CF5.25.04 | 4G2,5 | 10.0 | 102 | 176 |

(No 4x0,5 CF5 is listed in that datasheet; 0,25/0,34 come only in 15+ cores.)

CF130.UL (unshielded PVC, cheapest; 2014 datasheet) — [igus CF130.UL datasheet](https://static.chipdip.ru/lib/158/DOC011158721.pdf):

| Part | Cores | OD [mm] | Cu [kg/km] | Weight [kg/km] |
|---|---|---|---|---|
| CF130.02.03.UL | 3x0,25 | 5.0 | 9 | 25 |
| CF130.02.04.UL | 4x0,25 | 5.5 | 11 | 29 |
| CF130.03.02.UL | 2x0,34 | 5.0 | 8 | 26 |
| CF130.03.05.UL | 5x0,34 | 6.0 | 19 | 41 |
| CF130.05.02.UL | 2x0,5 | 5.5 | 11 | 38 |
| CF130.05.03.UL | 3G0,5 | 5.5 | 17 | 40 |
| CF130.05.04.UL | 4G0,5 | 6.0 | 22 | 48 |
| CF130.07.02.UL | 2x0,75 | 6.0 | 16 | 42 |
| CF130.07.04.UL | 4G0,75 | 6.5 | 32 | 59 |
| CF130.10.02.UL | 2x1,0 | 6.0 | 22 | 52 |
| CF130.10.04.UL | 4G1,0 | 7.0 | 43 | 76 |

The 2012 catalog adds CF130.15.03.UL 3G1,5 7.0 mm / 90 kg/km; CF130.15.04.UL 4G1,5 8.0 mm / 120 kg/km; CF130.25.04.UL 4G2,5 9.5 mm / 180 kg/km; it lists 4G0,5 at 6.5 mm / 60 kg/km (vs 6.0 / 48 in 2014) — [igus catalog 2012](https://static.chipdip.ru/lib/505/DOC027505847.pdf).

CF9 (unshielded TPE, 5 x d; 2012 catalog) — [igus catalog 2012](https://static.chipdip.ru/lib/505/DOC027505847.pdf):

| Part | Cores | OD [mm] | Cu [kg/km] | Weight [kg/km] |
|---|---|---|---|---|
| CF9.01.03 | 3x0,14 | 4.0 | 5 | 15 |
| CF9.02.02 | 2x0,25 | 4.5 | 5 | 18 |
| CF9.02.03.INI | 3x0,25 | 4.5 | 8 | 20 |
| CF9.03.04.INI | 4x0,34 | 5.0 | 13 | 31 |
| CF9.03.05.INI | 5x0,34 | 5.5 | 17 | 37 |
| CF9.05.02 | 2x0,5 | 5.0 | 10 | 31 |
| CF9.05.03 | 3x0,5 | 5.5 | 15 | 32 |
| CF9.05.04 | 4x0,5 | 5.5 | 20 | 36 |
| CF9.05.05 | 5x0,5 | 6.0 | 24 | 46 |
| CF9.07.05 | 5G0,75 | 6.5 | 36 | 58 |
| CF9.10.03 | 3G1,0 | 6.0 | 29 | 49 |
| CF9.10.04 | 4G1,0 | 6.5 | 38 | 56 |
| CF9.15.02 | 2x1,5 | 6.5 | 29 | 54 |
| CF9.15.04 | 4G1,5 | 7.5 | 58 | 86 |
| CF9.25.04 | 4G2,5 | 9.0 | 96 | 128 |

The ".INI" parts are proximity-sensor (initiator) cables with brown/blue/black(/white/green-yellow) cores — [igus catalog 2012](https://static.chipdip.ru/lib/505/DOC027505847.pdf).

CF10 (shielded TPE, 5 x d moving, 3 x d fixed; 2012 catalog) — [igus catalog 2012](https://static.chipdip.ru/lib/505/DOC027505847.pdf):

| Part | Cores | OD [mm] | Cu [kg/km] | Weight [kg/km] |
|---|---|---|---|---|
| CF10.02.04 | (4x0,25)C | 6.5 | 25 | 52 |
| CF10.03.05.INI | (5x0,34)C | 7.0 | 32 | 62 |
| CF10.05.04 | (4x0,5)C | 7.0 | 38 | 68 |
| CF10.05.05 | (5x0,5)C | 7.5 | 41 | 74 |
| CF10.07.04 | (4G0,75)C | 7.5 | 47 | 86 |
| CF10.07.05 | (5G0,75)C | 7.5 | 57 | 95 |
| CF10.10.02 | (2x1,0)C | 7.0 | 38 | 70 |
| CF10.10.03 | (3G1,0)C | 7.5 | 47 | 84 |
| CF10.10.04 | (4G1,0)C | 8.0 | 59 | 100 |
| CF10.15.04 | (4G1,5)C | 9.0 | 96 | 144 |
| CF10.15.05 | (5G1,5)C | 9.5 | 108 | 163 |

A later US reseller sheet for CF10 gives slightly smaller values (4x0.25 6.5 mm / 40 kg/km; 4x0.5 6.5 mm / 62 kg/km; 4x0.75 7.0 mm / 73 kg/km; 4x1 7.5 mm / 87 kg/km; 4x1.5 9.0 mm / 132 kg/km; 2x1 6.5 mm / 70 kg/km) and the same 5 x d moving / 3 x d fixed, 300 V, -35/+100 °C moving — [CableOrganizer CF10 spec sheet (reseller)](https://www.cableorganizer.com/cdn/shop/files/IGUS_Chainflex_CF10_Shielded_TPE_Control_Cables.pdf). An RS listing gives CF10 4x0.5 as 7 mm — [RS Components (reseller)](https://uk.rs-online.com/web/p/control-cable/5023193).

CF6 (shielded PVC, 6.8-7.5 x d; 2012 catalog): (4x0,25)C 7.5 mm / 72 kg/km; (5x0,34)C 8.0 / 106; (2x0,5)C 7.0 / 65; (5G0,5)C 8.5 / 114; (3G0,75)C 8.0 / 110; (4G0,75)C 8.5 / 120; (4G1,0)C 9.0 / 115; (3G1,5)C 9.0 / 155; (4G1,5)C 10.0 / 170; (4G2,5)C 13.0 / 275 — [igus catalog 2012](https://static.chipdip.ru/lib/505/DOC027505847.pdf).

CF2 (shielded PUR, 5 x d): (4x0,14)C 6.0 mm / 40 kg/km; (4x0,25)C 7.0 / 53; (4G0,75)C 10.0 / 160 — [igus catalog 2012](https://static.chipdip.ru/lib/505/DOC027505847.pdf).

CF98 (TPE, 4 x d): 3x0,25 5.0 mm / 25 kg/km; 3x0,34 5.0 / 28; 4x0,5 6.0 / 40 — [igus catalog 2012](https://static.chipdip.ru/lib/505/DOC027505847.pdf).

Bus/USB: igus CFBUS family (TPE / PUR / PVC jackets) is sold in 4-core 0.15-0.5 mm² shielded variants; RS listings show CFBUS.LB OD 8.5 mm at 4 x d, CFBUS.PVC 8.5 mm at 7 x d; an igus USB chain cable press item states a 12.5 x d minimum bend radius — [RS CFBUS listings (reseller)](https://uk.rs-online.com/web/p/control-cable/2100509?gb=s); [Automate.org news item (search snippet only; page returned 403)](https://www.automate.org/robotics/news/continuous-flex-cables-for-usb-applications).

Flex-life guarantee: igus guarantees chainflex cables for 36 months or up to 10 million double strokes (whichever first), computed per application by its online service-life calculator; test basis 3,800 m² lab, > 4,000 tests / 7,500 results — [igus chainflex guarantee page](https://www.igus.co.uk/info/chainflex-guarantee); [igus UK press](https://press.igus.co.uk/?p=501). The datasheet tables (above) tie each guaranteed stroke count (5 / 7.5 / 10 million) to a bend radius factor.

### Inferences
- A rule a checker can apply: required chain radius R ≥ k x d_max of the stiffest cable, with k from the series and the guaranteed strokes (CF9/CF10 5, CF5 6.8, CF130.UL 7.5 at < 10 m travel, 5 M strokes, room temperature). Desktop machines are always in the "< 10 m travel" column.
- Against aicad's chains (frame_data.py: CHAIN_10X15_R18, inner 10 x 15 mm; IGUS_08 inner height 15 mm at R25/R28/R38/R48), the largest legal cable diameter is R/k:
  - R18: 3.6 mm at 5 x d, 2.6 mm at 6.8 x d, 2.4 mm at 7.5 x d. No catalog stepper cable above fits; even CF9 2x0,25 (4.5 mm) needs R ≥ 22.5 mm. The R18 generic chain only suits thin hobby wire (an inference to check against the chain's own stated cable limit).
  - R28: 5.6 mm at 5 x d → CF9 4x0,5 (5.5 mm) fits; CF10 4x0,5 shielded (6.5-7.0 mm) does not.
  - R38: 7.6 mm at 5 x d, 5.6 at 6.8 x d, 5.1 at 7.5 x d → CF9/CF10 4-core 0.5-1.0 fit; CF5 4G0,75 (7.0 mm, needs 47.6 mm) and CF130.UL 4G0,5 (6.0 mm, needs 45 mm) do not.
  - R48: 9.6 mm at 5 x d → CF10 (4G1,5)C 9.0 mm (spindle/VFD) fits; CF5 4G0,75 fits (47.6 mm); a 7.5 x d servo cable of 9.1 mm (68 mm) does not.
- Weight per metre for a chain's cable load: 4-core 0.5 mm² 36-68 g/m, 4G1,5 shielded ~144 g/m.
- The cheaper PVC series (CF130.UL, CF5) trade a larger bend factor for price; in small desktop chains, the TPE 5 x d series is often the only one that fits the radius.

### Gaps
- Current (2024-2026) igus values for these exact parts were not fetched from igus.eu directly (product pages 404'd); all igus rows come from 2012-2015 PDFs. Diameters have changed by up to 0.5 mm between editions.
- igus CF270.UL.D / CF29 motor (VFD) cable rows for 4G1,5 not found; only 4G4 (12.5 mm) and 4G6 (14.5 mm) appeared in search snippets ([TME listing](https://www.tme.com/ca/en/details/cf270.ul.40.04.d/cables-for-power-chains-shielded/igus/)).
- Whether igus' "R" for a chain is to be compared directly with the cable's x d radius (igus chains quote R to the chain's centre/pitch line; the cable lies within ± inner height / 2 of it) is not stated in the fetched sources; the common practice is chain R ≥ the cable's minimum bend radius.
- The CFBUS USB cable's exact part, OD and cycle rating were not confirmed from a primary source.

## 2. LAPP and Helukabel chain-rated cables

### Takeaway
LAPP's ÖLFLEX FD 855 (C)P control cables and ÖLFLEX SERVO FD 796 CP motor cables, and UNITRONIC FD CP (TP) plus data cables, are rated 7.5 x d for continuous flexing and 4 x d fixed (FD 855 CP quoted 5 x d / 3 x d by one reseller), so they need larger chain radii than igus TPE cables of the same size.

### Cited Findings
- ÖLFLEX FD 855 CP 4G1 (shielded, PUR): OD 8.8 mm, 118 kg/km, 300/500 V, -40/+80 °C, "Extended Line" class; family covers 2x0.5 ... 36G2.5 — [LAPP e-shop](https://e.lapp.com/apac/p/drag-chain-cables/oelflex-fd-855-cp-4g1-0027637).
- ÖLFLEX FD 855 P 4G1.5 (unshielded): OD 8.7 mm, 300/500 V — [stex24 (reseller)](https://stex24.com/set-0027586-lapp-kabel-lflex-fd-855-p-4g1.5-mmqm-ad-8.7-mm-105208). A search summary gave FD 855 CP 5.0 x d continuous / 3.0 x d fixed; not verified on a LAPP page — [search snippet, LAPP/reseller pages](https://e.lapp.com/apac/p/drag-chain-cables/oelflex-fd-855-cp-4g1-0027637).
- ÖLFLEX SERVO FD 796 CP 4G1.5 (shielded motor/VFD cable): OD 9.1 mm; continuous flexing 7.5 x d (68.3 mm); fixed 4 x d (36.4 mm); up to 10 million bending cycles — [LAPP e-shop](https://e.lapp.com/apac/p/servo-and-motor-cables/oelflex-servo-fd-796-cp-4g1-5-0027950).
- UNITRONIC FD CP (TP) plus A 2x2x0.34 (twisted pairs, shielded, PUR): OD 7.3 mm, 69 kg/km; fixed 4 x d, flexing 7.5 x d; -40/+80 °C; up to 5,000,000 cycles; the page (Vietnamese) also gave max travel 5 m, 3 m/s and 3 m/s² (as extracted; treat as uncertain). Family OD 5.1-12.3 mm, 36-233 kg/km — [LAPP Vietnam product page](https://vn.lapp.com/products/11139516).
- UNITRONIC FD CP (TP) plus A 2x2x0.25: OD 6.6 mm, 7.5 x d flexing, 4 x d fixed, -40/+80 °C — [stex24 (reseller)](https://stex24.com/11139508-lapp-unitronic-fd-cptpplus-a-2x2x0.25-mmqm-awg24-ad-6.6-mm-105633).
- Helukabel SUPER-PAAR-TRONIC-C-PUR (shielded pairs) and SUPERTRONIC-C-PURö are its drag-chain data/control cables; a 2x0.75 SUPER-PAAR-TRONIC-C-PUR is 6.5 mm OD (RS listing) — [RS (reseller)](https://uk.rs-online.com/web/p/control-cable/0675287); the Helukabel shop page returned 403 — [Helukabel shop](https://shop.helukabel.com/us-en/supertronic-c-puroe-m49653).

### Inferences
- A 4-wire shielded stepper cable as twisted pairs (UNITRONIC FD CP plus 2x2x0.25, 6.6 mm at 7.5 x d) needs R ≥ 49.5 mm: larger than every IGUS_08 radius in aicad. An igus CF10 4x0,25 (6.5 mm at 5 x d → 32.5 mm) fits R38.
- A checker should store k (bend factor) per cable, not per brand, and allow a fixed-installation factor (3-5 x d) for the frame run outside the chain.

### Gaps
- No Helukabel numeric bend factors or OD tables were retrieved (403). Helukabel data is missing.
- LAPP ÖLFLEX FD 855 P/CP bend factors were seen only in search summaries, conflicting (5 x d vs the 7.5 x d of the rest of the FD range). Unverified.

## 3. What each machine's cables are (stepper, spindle, switch/probe, USB) and the electrical numbers

### Takeaway
Steppers: 4 conductors, 0.25-0.5 mm² chain cable is typical (a NEMA 17's own leads are 1 m with a 2.54 mm 4-pin connector; a NEMA 23's often 300 mm). Spindle: a VFD spindle uses 4-core (U, V, W, PE) 1.5 mm² shielded VFD/EMC cable with the shield clamped at the drive end, never replacing PE. Switches/probe: 2-3 conductor, 0.14-0.34 mm², shielded if run alongside motor cables. Voltage drop over desktop run lengths is small.

### Cited Findings
- StepperOnline 17HS19-2004S1 (NEMA 17, 2.0 A/phase, 1.60 Ω ±10 %, 3.0 mH, 0.59 Nm): lead length 1000 ± 15 mm ending in a black Harwin 2.54 mm 4-pin housing; pins 1 A+ black, 2 A- green, 3 B+ red, 4 B- blue — [StepperOnline drawing A0842 rev 0, 2025 (via Maritex)](https://static.maritex.eu/file/display/5sXxpHH1SP-JwnhJEZ0lhfX-xdYKZRi3/17HS19-2004S1_Full_Datasheet.pdf).
- StepperOnline 23HS22-2804S (NEMA 23, 2.8 A/phase, 0.9 Ω, 1.26 Nm, 4 leads): lead wire length 300 mm — [Oz Robotics (reseller copy of StepperOnline specs)](https://ozrobotics.com/shop/nema-23-bipolar-1-8deg-1-26nm-and-2-8a-with-4-wires/).
- VFD spindle (1.5-2.2 kW): 4-core 1.5 mm² EMC/VSD cable with braid screen, 300/500 V, 16 A; U/V/W/PE to the VFD, shield clamped to the cabinet's central ground near the VFD; "the shield cannot replace a PE wire" — [mycncuk forum (anecdotal)](https://www.mycncuk.com/archive/index.php/t-4985.html); [Avid CNC forum (anecdotal)](https://forum.avidcnc.com/t/what-wire-for-vfd-spindle-chinese-water-cooled-2-2kw/1759).
- Conductor resistance, IEC 60228 class 5 (flexible) copper, max at 20 °C: 0.5 mm² 39.0 Ω/km, 0.75 mm² 26.0 Ω/km, 1.5 mm² 13.3 Ω/km — [mycableengineering IEC 60228 table](https://mycableengineering.com/knowledge-base/iec-60228-dc-resistance).
- igus .INI cables (CF9/CF10 3x0,25, 4x0,34, 5x0,34 with brown/blue/black/white/green-yellow) are sold for proximity sensors (inductive limit switches) — [igus catalog 2012](https://static.chipdip.ru/lib/505/DOC027505847.pdf).

### Inferences
- Voltage drop example: NEMA 23 at 2.8 A over a 2 m motor run (4 m loop) in 0.5 mm²: 4 m x 39 Ω/km = 0.156 Ω → 0.44 V, about 17 % of the 0.9 Ω winding's resistance; at 0.25 mm² (roughly 78 Ω/km by scaling, not from the standard) double that. A useful check is cable loop resistance as a fraction of phase resistance (or I·R drop vs supply), flagging thin wire on high-current NEMA 23s.
- For a manufacture cut length, the motor's own lead length (1000 mm NEMA 17 / 300 mm NEMA 23) sets whether an extension and an inline connector are needed before the chain.
- Router cable set (inference from the machine list): X/Y/Z steppers 4x0.5 (or 4x0.25 shielded), spindle 4G1.5 shielded (VFD) or 2x1.0 + PE (DC 48 V spindle), limit switches 3x0.25 (.INI type), probe 2x0.25 shielded, plus USB from controller to PC (fixed, not in chain). Plotter: 2 steppers 4x0.25-0.5, 2 endstops 2-3x0.25, a pen servo 3x0.25 (signal/+5V/GND).

### Gaps
- DC spindle (e.g. 300-500 W 48 V) cable sizing and servo (hobby RC pen servo) cable specs were not sourced.
- A manufacturer statement of a NEMA 17/23 lead's AWG (commonly cited as 22-26 AWG, UL1007) was not found in the fetched datasheet.
- USB 2.0 length limit (5 m) and chain-rated USB cable data were not sourced from a primary document.

## 4. How a non-flex cable fails in a chain; chain filling rules

### Takeaway
Ordinary cables in a chain fail by conductor breakage (strands fatigue or are pulled by a core that cannot carry the bending load), corkscrewing (layer-stranded cores release torsion), jacket abrasion and shield breakage. igus' filling rules: ≥ 10 % clearance all round for round cables, separators when two cables could cross (d1 + d2 ≤ 1.2 x inner height), compartments no taller than 1.5 x d for side-by-side cables, cables laid straight and strain-relieved at both ends.

### Cited Findings
- Failure modes (igus): loss of continuity (conductors sever when cores are twisted with wrong pitch length/direction or the core cannot take the load); insulation damage (bending fatigue, internal abrasion, broken strands piercing insulation); corkscrew / pigtail ("mechanical deformation of the entire cable"; layer-stranded cables are more susceptible than bundled ones); jacket abrasion; jacket swelling/cracking (oil, temperature); shield breakage → EMC problems — [igus: unharnessed cables failure modes](https://www.igus.com/company/unharnessed-cables-cable-failure-modes-ca); [igus toolbox: 6 most common causes of cable failure](https://toolbox.igus.com/3947/6-most-common-causes-of-cable-failure).
- What chain cables do differently (igus CF5 datasheet): fine-wire strand conductors (DIN EN 60228), bundles with optimised pitch length and direction at ≥ 12 cores, a centre element for tensile stress at ≥ 5 cores, pressure-extruded gusset-filling jacket — [igus CF5 datasheet](https://static.chipdip.ru/lib/237/DOC028237898.pdf).
- Filling rules: clearance at least 10 % all round for round electrical cables, 20 % hydraulic hoses, 5-10 % pneumatic, 15-20 % media hoses; if d1 + d2 > 1.2 x inner height no separation is needed, if ≤ 1.2 x hi a separator or shelf must be fitted; with several similar cables side by side the compartment's clearance height must not exceed 1.5 x the cable diameter; strain relief at both ends (exceptionally moving end only), placed 10-30 x d from the bend; cables must move freely lengthwise, sideways and along the radius, exert no tensile force on the chain, and be laid straight, not twisted, not uncoiled over the spool's top — [igus e-chain wiki: filling rule](https://www.igus.eu/energy-chain/wiki/filling-rule).
- For high speed (> 0.5 m/s) and many cycles (> 10,000 per year), cables must not be laid on top of each other without horizontal separation — [igus UK: filling cables and hoses (search summary)](https://igus.co.uk/info/energy-chains-filling-cables-and-hoses).

### Inferences
- Fill check sketch: for each cable, d x 1.1 must fit the inner height; Σ(d_i x 1.1) + separators ≤ inner width; pairs with d1 + d2 ≤ 1.2 x hi need a separator between them. For CHAIN_10X15_R18 (10 mm inner height): max cable 9.1 mm by clearance, but its R18 radius limits cables to ~3.6 mm anyway (section 1). For IGUS_08 (15 mm inner height): any two cables under 18 mm combined (all desktop cables) next to each other need a separator, or the 1.5 x d compartment rule.
- The cut length of a cable through a chain should add the strain-relief stand-off (10-30 x d at each end of the chain) to the chain length L; the cable lies on the chain's neutral line only approximately.

### Gaps
- No quantitative cycles-to-failure data for a non-flex (e.g. PVC hook-up or generic "4-core stepper extension") cable in a chain was found; failure is described qualitatively only.

## 5. Connectors at the ends

### Takeaway
Stepper motors ship with 2.54 mm (0.1") 4-pin housings (Harwin/Dupont-like) or JST-XH/PH; boards take JST-XH (3 A) or screw terminals; panel-mount routers use GX16 aviation plugs (4-7 A per pin, seller ratings); Molex Micro-Fit 3.0 carries 5 A per circuit.

### Cited Findings
- JST XH: 2.5 mm pitch, 3 A AC/DC, 250 V, 22-30 AWG — [Digi-Key XH series highlight](https://www.digikey.ch/en/product-highlight/j/jst/xh-series-connectors).
- JST PH: 2.0 mm pitch, 2 A (AWG 24), 100 V — [JST UK ePH datasheet](https://www.jst.co.uk/downloads/series/ePH-H_(19-04-02).pdf) (as summarised in search; not opened).
- Molex Micro-Fit 3.0: 3.0 mm pitch, up to 5 A, 250 V — [RS Micro-Fit 3.0 listings (reseller)](https://uk.rs-online.com/web/p/pcb-headers/1671680?gb=s).
- GX16 aviation connectors: ratings vary by seller and pin count: 4-pin 5 A / 125 V; GX16-2 7 A; GX16-3 5 A / 250 V; some list 4 A / 125 V — [Olimex GX16-4](https://www.olimex.com/Products/Components/Connectors/CONNECTOR-GX16-4/); [Probots (reseller)](https://probots.co.in/4-pin-gx16-male-to-female-aviation-plug.html). No manufacturer standard exists; these are generic Chinese parts.
- NEMA 17 17HS19-2004S1 ends in a Harwin 2.54 mm 4-pin female housing — [StepperOnline drawing](https://static.maritex.eu/file/display/5sXxpHH1SP-JwnhJEZ0lhfX-xdYKZRi3/17HS19-2004S1_Full_Datasheet.pdf).

### Inferences
- A cable's termination allowance for cut length: strip/crimp length plus the connector body (roughly 10-25 mm per end for these housings; not sourced).
- A NEMA 23 at 2.8-4.2 A/phase exceeds a JST-PH's 2 A and is near JST-XH's 3 A; a connector check (phase current ≤ contact rating) would catch this.

### Gaps
- Strip lengths and termination allowances per connector (JST crimp spec sheets) not fetched.
- GX16 ratings have no authoritative source.
- Service-loop length conventions (how much spare at each end for manufacture) were not found in an authoritative source; see harness_length_methods.md in this folder if it covers them.
