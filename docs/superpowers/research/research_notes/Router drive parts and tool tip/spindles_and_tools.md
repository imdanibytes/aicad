# Spindles, trim routers, collets and cutters for desktop CNC routers (bought parts)

Scope: hobby/desktop routers in the 300 W to 2.2 kW range. The note covers the cutting head as a catalog part: the clamped envelope, the tool axis, the collet nut, the cutter, and the tool tip that results. Every number carries a label:
- **[maker data]**: the manufacturer's page, manual or datasheet, or the manufacturer's own reseller drawing.
- **[vendor data]**: a CNC-machine vendor (Carbide 3D, Sienci, Onefinity, RatRig, Ooznest, Probotix, Mekanika) describing a part it sells.
- **[typical]**: generic marketplace listings (eBay, Amazon-class, AliExpress-class resellers). Treat these as "typical", not as one product's specification.
- **[community]**: forum measurements.
- **[snippet]**: read only from a search-engine summary, because the page itself was blocked (403/404, JS-rendered or captcha). Lower confidence.
- **[derived]**: my own arithmetic from cited numbers.

Fully read primary documents:
- Makita RT0700C/RT0701C instruction manual;
- DeWalt DWP611 and DCW600 manuals;
- the Bosch PR20EVS spec table;
- the DamenCNC 2D dimension drawing of the AMB (Kress) 800 FME-Q;
- the REGO-FIX ER System catalog (COL1125, 2015), as extracted PDF text;
- Carbide 3D's Shopify product data (cutter tables, mounts, spindles) pulled as JSON.

Unit conversions: 1 in = 25.4 mm, 1 lb = 0.4536 kg, 1 ft·lb = 1.356 N·m.

---

## 1. Compact trim routers on hobby CNCs: clamp diameter, envelope, mass, ratings, collet, runout, tool-tip position

### Takeaway
Three clamp diameters cover nearly all hobby trim routers:
- **65 mm**: Makita RT0701C/RT0700C, Carbide Compact Router (a Makita clone), Katsu and other clones. Vendors state this directly.
- **~69 mm**: DeWalt DWP611/DCW600. This figure is vendor and community only; measurements of 68 to 69 mm are reported, and DeWalt publishes no diameter.
- **43 mm**: the "Euro neck" of the Kress/AMB 800/1050 FME. It is the only one with a published toleranced drawing: Ø43 −0.02/−0.15, a 24 mm collar, and the nut face 27.7 mm ahead of the collar face.

Makita and DeWalt publish rpm, current, collet and weight. Neither publishes the neck length, the nose length (housing to collet nut) or runout. Runout comes only from community dial-indicator readings, typically about 0.04 mm (0.0015 in) with the stock 1/4 in collet.

### Cited Findings

**Makita RT0701C (US, 120 V) / RT0700C (export, 230 V)**
- Specs [maker data]:
  - collet chuck capacity 1/4 in and 3/8 in;
  - no-load speed 10,000–30,000 /min;
  - overall length 200 mm (7-7/8 in);
  - net weight 1.8 kg (3.9 lb), EPTA-Procedure 01/2003.

  Source: [Makita RT0700C/RT0701C instruction manual](https://cdn.makitatools.com/apps/cms/doc/prod/RT0/647d7eb3-3b81-48d3-b5c1-3ae0fe4e121d_RT0701C_IM.pdf)
- Speed dial [maker data]: setting 1 = 10,000; 2 = 12,000; 3 = 17,000; 4 = 22,000; 5 = 27,000; 6 = 30,000 min⁻¹. The manual also says to "Insert the bit all the way into the collet cone". — [Makita manual](https://cdn.makitatools.com/apps/cms/doc/prod/RT0/647d7eb3-3b81-48d3-b5c1-3ae0fe4e121d_RT0701C_IM.pdf)
- US product page [maker data]:
  - 6.5 A;
  - "1-1/4 HP" maximum horsepower;
  - "Overall Length: 7-7/8 in";
  - net weight 3.9 lb;
  - fixed (trimmer) base;
  - heavy-duty aluminium motor housing;
  - included 1/4 in collet part no. 763637-1; a 3/8 in collet 763619-3 is sold separately;
  - electronic speed control and soft start.

  Source: [makitatools.com RT0701C](https://www.makitatools.com/products/details/RT0701C)
- RT0700C, Makita India [maker data]:
  - 710 W input;
  - collet "6 mm, 8 mm or 1/4 in, 3/8 in";
  - 10,000–30,000 rpm;
  - L×W×H 89 × 89 × 200 mm;
  - net weight 1.8–2.7 kg (3.9–6.0 lb);
  - cord 2.5 m.

  Source: [Makita India RT0700C](https://makita.in/product/rt0700c/). The 89 × 89 footprint is the trimmer base, so the 200 mm is the height with the base fitted [inference].
- Clamp (body) diameter 65 mm:
  - [vendor data] Carbide 3D sells a bushing that "adapts the original Shapeoko 3 spindle mount from 69mm to 65mm for use with the Carbide Compact Router and the Makita Trim router" — [Carbide 3D Shapeoko 3 router bushing](https://shop.carbide3d.com/products/shapeoko-3-router-bushing). Its HD 65 mm mount is for "Carbide Compact Router, Makita Router, or any other 65MM spindle" — [Carbide 3D HD 65 mm mount](https://shop.carbide3d.com/products/shapeoko-hd-65mm-spindle-mount).
  - [community] "65 mm on Makita RT0702C" — [Onefinity forum, Router diameter](https://forum.onefinitycnc.com/t/router-diameter/22758). One Carbide 3D forum post says "66MM", which conflicts with the vendor figure — [Carbide 3D forum](https://community.carbide3d.com/t/makita-router-trimmer-base-fits-carbide-router/72587).
- Runout, Makita [community, vendor blog]: Sienci measured "around 0.0015 in" (0.038 mm) of runout with the stock 1/4 in collet and a 1/4 in bit, on new and heavily used routers. A 1/4→1/8 in collet adapter gave 0.0045–0.006 in (0.11–0.15 mm). A 1/8 in precision collet gave 0.0015–0.003 in (0.04–0.08 mm). The author calls the measuring tools "not great". — [Sienci, 1/8 in precision collet for Makita RT0701](https://sienci.com/2020/12/22/1-8-precision-collet-for-makita-rt0701-routers-now-available/)
- Further Makita forum readings [community]: 0.0015 in and 0.0025 in on two routers with an aftermarket precision collet. One outlier reported 0.017 in (0.43 mm). A poster "could not find where Makita publishes their runout specifications". — [Sienci forum, Makita router shaft runout](https://forum.sienci.com/t/makita-router-shaft-runout-problem/13764)

**Carbide Compact Router (Makita clone) and the ER-11 version**
- [vendor data] "a 65mm diameter body meant to be clamped into our CNC Routers". It comes in a version with proprietary collets and an ER-11 version, and ships with 1/8 in and 1/4 in collets. Clamping: "7Nm of torque on the two clamping screws should be sufficient." — [Carbide 3D docs, Carbide Compact Router](https://carbide3d.com/hub/docs/carbide-compact-router/)
- [vendor data] 65 mm diameter, 12,000–30,000 rpm, 12 ft cord, 120 V US only. The ER-11 version has a maximum cutter of 1/4 in, and "Other than the collets, there is no difference." — [Carbide 3D shop, Compact Router](https://shop.carbide3d.com/products/carbide-compact-router); [Carbide 3D shop, ER-11 Compact Router](https://shop.carbide3d.com/products/er11-compact-router)
- [snippet] Dial setting 1 ≈ 11,000 rpm and setting 6 ≈ 31,000 rpm — [Carbide 3D shop](https://shop.carbide3d.com/products/carbide-compact-router)
- [community, Carbide 3D rep quoted] "the C3D router is a clone of the Makita"; the "rebuild parts are the same". — [Carbide 3D forum](https://community.carbide3d.com/t/makita-router-trimmer-base-fits-carbide-router/72587)

**DeWalt DWP611 (corded) / DCW600 (20 V cordless)**
- DWP611 page [maker data]:
  - 7 A;
  - "1.25hp motor";
  - max speed 27,000 rpm;
  - "Extended 8-slot 1/4 in. Collet";
  - up to 1.5 in (38 mm) depth travel with standard base;
  - aluminium motor housing and base.

  Source: [dewalt.com DWP611](https://www.dewalt.com/product/dwp611/125-hp-max-torque-variable-speed-compact-router-with-leds)
- DWP611 manual [maker data]: variable speed 16,000–27,000 RPM. Dial settings: 1 = 16,000; 2 = 18,200; 3 = 20,400; 4 = 22,600; 5 = 24,800; 6 = 27,000. "Do not use router bits with a diameter in excess of 1-3/8 in (34.9 mm)". Bit insertion: insert the shank "as far as it will go and then pull it out about 1/16 in (1.6 mm)". — [DWP611 manual N336740](https://assets.dewalt.com/GLOBALBOM/QU/DWP611/1/Instruction_Manual/EN/N336740_DWP611.pdf)
- DCW600 manual [maker data]: "7 speeds between 16000 and 25500 RPM", 20 V max, 1/4 in (6.4 mm) shank collet. Insertion is the same as the DWP611: in fully, then out about 1/16 in. — [DCW600 manual](https://assets.dewalt.com/GLOBALBOM/QU/DCW600B/1/Instruction_Manual/EN/NA115327_DCW600_JUL22.pdf)
- DWP611 weight [snippet/retail]: retail listings give 4.1 lb (1.86 kg); some give 4.6 lb (2.09 kg). DeWalt's page gives no weight. — [search summary of retail listings, e.g. Coastal Tool](https://coastaltool.com/products/dewalt-dwp611-1-1-4-hp-max-torque-variable-speed-compact-router)
- DWP611 clamp diameter:
  - [vendor data] Carbide 3D's HD 69 mm mount is for 69 mm spindles. Its Shapeoko 3 mount was 69 mm, for the DeWalt — [Carbide 3D HD 69 mm mount](https://shop.carbide3d.com/products/shapeoko-hd-69mm-spindle-mount); [Carbide 3D bushing](https://shop.carbide3d.com/products/shapeoko-3-router-bushing).
  - [community] "its 69 mm diameter" — [Onefinity forum, DWP611 vs RT0701](https://forum.onefinitycnc.com/t/dewalt-dwp611-trim-router-versus-makita-rt0701/14193).
  - [community] "68 mm on Dewalt DWP611" — [Onefinity forum, Router diameter](https://forum.onefinitycnc.com/t/router-diameter/22758).
  - [snippet] "aluminum barrel is 68.75mm" — [search summary, V1 Engineering / OpenBuilds threads](https://forum.v1engineering.com/t/iso-dewalt-dwp-611-mount/5999).
  - [snippet, conflicting] a Sienci FAQ summary says the DWP611 uses Sienci's 71 mm mount — [Sienci FAQ](https://sienci.com/faq/lm-faq/what-router-should-i-get-and-what-size-router-mount-do-i-need/). That page now returns 404.

**Bosch Colt PR20EVS and Bosch GKF 600**
- PR20EVS [maker data]:
  - 5.6 A, 1 HP max, 120 V;
  - no-load 16,000–35,000 rpm;
  - collet 1/4 in (self-releasing collet chuck);
  - height 7.5 in (190.5 mm), length 3.5 in (88.9 mm), width 3.75 in (95.3 mm), all with the fixed base;
  - weight 3.3 lb (1.50 kg);
  - base opening 1-9/16 in (39.7 mm);
  - fixed-base depth range 1-3/16 in (30.2 mm);
  - fixed base accepts bits up to 1-5/16 in (33.3 mm).

  Source: [boschtools.com PR20EVS](https://www.boschtools.com/us/en/products/pr20evs-060160A71A)
- GKF 600 [snippet/retail]: 600 W nominal input, 33,000 rpm no-load, 1.5 kg, collets 6 mm and 8 mm, max cutter 25 mm. — [Toolbrothers GKF 600 listing](https://toolbrothers.de/en/products/bosch-gkf-600-professional-kantenfrase-im-handwerkerkoffer-mit-parallelanschlag-und-fuhrungshilfe-060160a100); [Galaxus](https://www.galaxus.ch/en/s4/product/bosch-professional-gkf-600-edge-router-routers-disc-cutters-7313051)

**Katsu and other clones**
- [vendor data] Ooznest's 65 mm WorkBee mount lists as compatible: Makita RT0700CX4, RT0702CX4, "Katsu Palm Router", RT0700C. Its height tool positions "65 and 69mm Router Heads such as WorkBee Router Head, DeWalt, Katsu, and Makita" on one side and "43mm Router Heads such as Mafell and Kress" on the other. — [Ooznest 65 mm WorkBee router mount](https://ooznest.co.uk/65mm-workbee-router-mount)
- [snippet/typical] Katsu 710 W: 10,000–30,000 rpm, 1/4 in and 3/8 in collets, listing weight 2.6 kg (likely with bases). — [desertcart Katsu listing](https://www.desertcart.co.th/products/47947362)
- [community] The MLCS trim router is also reported as a 65 mm body. — [FOG, list of 65 mm trim router motors](https://festoolownersgroup.com/threads/list-of-65mm-trim-router-motors.75073)

**Kress/AMB 800 FME-Q (43 mm Euro neck): the only fully dimensioned router found**
- DamenCNC drawing 3246 [maker data, reseller drawing dated 5-1-2021]:
  - clamping collar Ø43 −0.02/−0.15 mm;
  - collar length 24 mm (step to body);
  - body behind the collar 228.3 mm; collar plus body 252.3 mm;
  - overall 280 mm from the collet-nut face to the body rear (cord strain relief excluded);
  - body cross-section 67.1 × 71.4 mm max;
  - cord strain relief 81.4 mm long;
  - nut wrench 17 mm (AMB wrench 1413), spindle flats 14 mm;
  - "Standard AMB collet system" with an 8 mm collet included;
  - 800 W input / 420 W output, 10,000–29,000 rpm, 6-position knob, 230 VAC;
  - motor weight 1.4 kg.

  Source: [DamenCNC 3246 AMB (Kress) 800 FME-Q 2D dimensions](https://www.damencnc.com/userdata/file/3246-3_AMB_(Kress)_800_FME-Q_(230VAC)_2D_Dimensions.pdf)
- [vendor data] "Motor flange made of steel with double bearing" (43 mm). — [DamenCNC Kress 800 FME](https://www.damencnc.com/en/amb-kress-800-fme-q-230vac/a5)

### Inferences
- **[derived] Kress tool-tip datum.** The collet-nut face sits 280 − 252.3 = **27.7 mm** ahead of the front face of the Ø43 collar. Tool tip below the collar face = 27.7 mm + stickout below the nut face.
- **[derived] Electrical input.** Makita 6.5 A × 115 V ≈ 750 VA, consistent with the 710 W export rating. DeWalt 7 A × 120 V = 840 VA. Bosch Colt 5.6 A × 120 V = 672 VA. The "HP" figures are "max/peak" marketing values, not shaft output. The only published output figure is Kress's 420 W out for 800 W in, a ratio of about 0.5.
- **Catalog model for a trim router.** Model it as:
  - a cylinder of the clamp diameter (65 / 69 / 43 mm) as the clamp band;
  - a larger motor/cap section above;
  - a short spindle nose with the collet nut below.

  The tool axis is the cylinder axis. The tip offset is nose length + stickout. Trust only the Kress nose length (27.7 mm); treat Makita/DeWalt nose and neck lengths as parameters until measured.
- The DWP611 clamp diameter is best modelled as **69 mm nominal**, with a 68–69 mm measured range. A 69 mm clamp with a split slot tolerates the 68.75 mm reading. Sienci's "71 mm" appears to be a mount bore or adapter size, not the body.
- Speed floors matter for router-as-spindle. Makita and Carbide bottom out at 10–12 k rpm, DeWalt at 16 k, Bosch Colt at 16 k. VFD spindles (§2) go down to 6–8 k.

### Gaps
- Makita, DeWalt and Bosch publish neither the clamp-band length (cylindrical neck length), nor the housing-to-collet-nut distance, nor the collet-nut OD. No manufacturer drawing was found. These need measuring or a vendor CAD model; the Carbide 3D/Onefinity STEP files were not found.
- No published runout spec from Makita, DeWalt or Bosch. Only community dial-indicator figures exist.
- The Bosch Colt clamp diameter was not found from any reliable source.
- The DWP611 weight is not on DeWalt's page; the retail figures conflict (4.1 vs 4.6 lb).
- Makita/DeWalt collet-nut geometry and collet-cone depth: not found.

---

## 2. DC and VFD spindles: 52 mm (300–500 W ER11), 55 mm, 65 mm, 80 mm (1.5/2.2 kW ER16/ER20)

### Takeaway
- **52 mm brushed DC spindles (ER11):** essentially generic.
  - 300 W: 172 mm long, 12–48 V, 12,000 rpm at 48 V, 0.4 N·m.
  - 400 W: 186 mm.
  - 500 W: about 199–200 mm including the fan, 1.4 kg, 0.6 N·m "peak".
  - Runout 0.01–0.05 mm.
- **65 mm VFD spindles:** 0.8–1.5 kW, about 195 mm long, about 3 kg, ER11 or ER16, 24,000 rpm, 2 × 7002 + 2 × 7000 angular-contact bearings.
- **80 mm 2.2 kW spindles:** about 213–240 mm long depending on whether the nut and nose are counted, 5.3–5.4 kg, ER20 with an ER20-A nut (M25 × 1.5, 30 mm wrench, 22 mm shaft flats), 220 V 8 A, 0–400 Hz to 24,000 rpm, 7005 + 7002 P4 bearing pairs, stated runout 0.005–0.01 mm.

Almost all of these are generic Chinese parts (Huanyang/"G-Penny"/Jianken class). Even CNC vendors (Sienci, Carbide 3D, RatRig, Probotix) give only Ø × L, mass, collet and rpm. No source found gives the nose length (body face to nut face).

### Cited Findings

**52 mm brushed DC, ER11 [typical/vendor data]**

| Model / class | V | rpm | Torque | Length | Mass | Runout | Source |
|---|---|---|---|---|---|---|---|
| Genmitsu 300 W Ø52 | 12–48 V DC (12 V→3000, 24 V→6000, 36 V→9000, 48 V→12000 rpm) | 3000–12000 | 400 mN·m | 172 mm "motor length" | n/a | 0.01–0.04 | [SainSmart Genmitsu 300 W](https://www.sainsmart.com/products/genmitsu-cnc-lathe-air-cooled-300w-spindle-motor-with-power-converter) [vendor] |
| 400 W Ø52 | 12–48 V DC | 3000–12000 | 500 mN·m | 186 mm | n/a | n/a | [Makerstore listing](https://www.makerstore.com.au/?p=91033) [snippet] |
| 500 W Ø52 (generic) | 48 V DC | 12000 idle | 600 mN·m | n/a | n/a | 0.01–0.03 mm | [VXB 500 W 52 mm ER11](https://vxb.com/products/beefy-500w-cnc-spindle-motor-with-er11-chuck-52mm) [typical] |
| 500 W Ø52 (generic) | 48 V | 12000 | 600 mN·m | ~200 mm total; "collet part" ~45 mm; "chuck part" Ø~16 mm | n/a | n/a | [listing via search summary](https://www.walmart.com/ip/12592002249) [snippet] |
| TwoTrees 500 W | n/a | 12000 | 0.6 N·m peak | 199 mm "including fan clamping area and motor" | 1.4 kg | 0.01–0.03 | [Grobotronics TwoTrees 500 W](https://grobotronics.com/twotrees-500w-high-speed-spindle-motor-kit.html) [typical] |
| 500 W kit (100 V DC) | 100 V DC (220/110 V AC PSU) | 3000–12000 | 0.55 N·m max | n/a | n/a | 0.03–0.05 mm | [Tindie 500 W kit](https://tindie.com/products/topdirect2023/cnc-spindle-motor-kit-500w-spindel-power-supply) [typical] |
| 300 W Ø52, smaller | n/a | n/a | n/a | 175 mm | n/a | n/a | [search summary of 300 W listings](https://store.open-electronics.org/CNC-Machines/ELEMANDER11---Spindle-motor-36-Vdc---300-watt) [snippet] |

- The Genmitsu 300 W ships with an ER11 1/8 in collet and a 480 W, 10 A max converter — [SainSmart](https://www.sainsmart.com/products/genmitsu-cnc-lathe-air-cooled-300w-spindle-motor-with-power-converter)
- 52 mm clamps are sold bundled ("52mm with screws") — [Tindie kit](https://tindie.com/products/topdirect2023/cnc-spindle-motor-kit-500w-spindel-power-supply)

**55 mm**
- No reliable 55 mm hobby spindle data was found. A search summary says the 55 mm brushless units found were 24 V parts for 3018-class machines, and the common 48 V parts are 52 mm brushed — [search summary](https://www.makerstore.com.au/?p=91033) [snippet]. SainSmart also sells a 44 mm brushless 3018 spindle — [SainSmart 44 mm brushless](https://sainsmart.com/products/open-box-3018-44mm-brushless-motor-spindle) [snippet].

**65 mm VFD spindles**
- 800 W water-cooled ER11 [typical]:
  - Ø65 × 195 mm;
  - 0–24,000 rpm, 400 Hz, 220/110 V;
  - bearings "2×7002C P4 DT & 2×7000C P4 DT";
  - max torque 0.32 N·m.

  Source: [ubuy listing, 800 W 65 mm ER11](https://www.ubuy.com.ph/product/M5R3BTERC-800w-220v-er11-65mm-water-cooled-spindle-motor-kit-with-er11-collet-nut-and-4-bearings-speed-24000rpm-400hz-for-cnc-engraving-milling-machine) [snippet]. An eBay.de title gives "φ65*195mm", 4 bearings, 24,000 rpm — [eBay.de 283977125031](https://www.ebay.de/itm/283977125031) [snippet].
- 1.5 kW air-cooled ER11, 65 mm [typical]: 110 V AC, 24,000 rpm, "around 3.0 kg", "Four angular contact bearings", needs a VFD. — [VXB 1.5 kW 65 mm](https://vxb.com/products/15kw-er11-air-cooled-spindle-motor-65mm-shaft-110v)
- Carbide 3D 65 mm VFD Spindle Kit v2 [vendor data]: "65mm Air-cooled 1200W spindle", ER-16 (previous version ER-11), maximum cutter 3/8 in / 10 mm, 8k–24k rpm. "The spindle body extends further toward the collet". "Upgraded to larger spindle bearings". The kit is "significantly heavier than a standard trim router". — [Carbide 3D 65 mm VFD Spindle Kit](https://shop.carbide3d.com/products/vfd-spindle-kit)
- Onefinity/Redline 65 mm 1.5 kW air-cooled 110 V [vendor data via snippet]: ER11 for 1/8 and 1/4 in tools, "four ceramic bearings standard". — [Onefinity spindle 65 mm 1.5 kW](https://www.onefinitycnc.com/product-page/onefinity-spindle-by-redline-cnc-65mm-1-5kw-air-cooled) [snippet]

**80 mm VFD spindles, 1.5–2.2 kW, ER16/ER20**
- RatRig 2.2 kW water-cooled kit (Huanyang VFD) [vendor data]:
  - "ø 80 x 213mm", N.W. 5.3 kg;
  - ER20;
  - 2.2 kW, 24,000 r/min, 220 V, 8 A, 0–400 Hz;
  - runout 0.01 mm; "Coaxality: 0.025 mm";
  - bearings "P4 DT 7005 bearings (2pcs), P4 DT 7002 bearing (2pc)";
  - pump 75 W, 3200 L/h; hose 5 mm ID / 8 mm OD.

  Source: [RatRig 80 mm 2.2 kW spindle kit](https://ratrig.com/products/spindle-kit-80mm-2-2kw-spindle-with-huanyang-vfd-collet-set-water-cooled)
- Jianken-type 2.2 kW water-cooled [snippet]: Ø80 × 240 mm, 5.3 kg, bearings 7005 ×2 + 7002 ×1, runout 0.01 mm, ER20. — [Makerstore listing](https://www.makerstore.com.au/?p=14015)
- Huanyang GDZ80-2.2B [snippet]: Ø80, 24,000 rpm, 2.2 kW, 220 V, 8 A, 400 Hz, ER20, water-cooled, about 5 kg. Size is given as "Ø80 x 230mm" in one place and "80×215mm" in another. Bearings 7005CP4×2 + 7002CP4×1; torque 0.91 N·m. — [desertcart GDZ80-2.2 listing](https://www.desertcart.lk/products/86939067)
- Probotix 2.2 kW (air or water) [vendor data]: ER-20, "80x215mm", runout "Less than 0.005mm", 0–24,000 rpm, 220 V. — [Probotix wiki, Spindles and VFDs](https://www.probotix.com/wiki/index.php/Category:Spindles_and_VFDs)
- Sienci 1.5 kW (110 V) and 2.2 kW (220 V) air-cooled [vendor data]: body Ø80 mm, "Collet nut: ER20-A, M25x1.50mm", "Spindle weight: 5.4KG or 11.9lbs", 7,500–24,000 rpm. Both kits include ER20 1/8, 1/4, 3/8 and 1/2 in collets. — [Sienci spindle specifications](https://resources.sienci.com/?p=22503)
- Carbide 3D 80 mm kit [vendor data]: "80mm Water-cooled 2.2kW spindle", ER-20, max cutter 1/2 in / 12 mm, 8k–24k rpm. It comes with a gas-strut kit "to account for the added weight on your Z-axis". — [Carbide 3D 80 mm VFD spindle](https://shop.carbide3d.com/products/vfd-spindle-80mm)
- Mekanika 2.2 kW ER20 air-cooled [vendor data]: current 6 A, 3-phase, 1–400 Hz, "Bearing Type : 2*7005DB P4", balanced ER20 nut, ER20 collets 1–12 mm. — [Mekanika VFD spindle 2.2 kW](https://www.mekanika.io/shop/vfd-spindle-22kw-4317)
- 1.5 kW 80 mm air-cooled [snippet]: GDZ-80F-1.5 Ø80 × 195 mm, 110 V 15 A; similar ER16 units are "80x200mm" with 4 bearings. — [search summary of eBay listings](https://www.ebay.de/itm/405148590478)
- Wrenches on 2.2 kW spindles: "22mm wrench (spanner) for the shaft", "30mm wrench for the nut" — [BuildYourCNC FAQ 15558](https://buildyourcnc.com/FAQ/15558) [vendor]. "The ER20 collet nut uses a 30mm wrench." — [Sienci forum, AltMill 2.2 kW ER20 nut](https://forum.sienci.com/t/altmill-2-2kw-er20-spindle-nut/25613) [community]
- Capacity: "The 80 mm models are available for ER-20 collets which means tools shanks up to 13 mm." — [Onefinity forum](https://forum.onefinitycnc.com/t/huanyang-2-2kw-spindle-nut-er20a/19320/14) [community]

### Inferences
- **[derived] VFD spindle torque at rated speed:** T = P/ω. 2.2 kW at 24,000 rpm gives 0.875 N·m, which matches the 0.91 N·m listing. 1.5 kW gives 0.60 N·m; 1.2 kW gives 0.48 N·m; 0.8 kW gives 0.32 N·m, which matches the 800 W listing exactly. These spindles are constant-torque below base speed on a VFD, so power falls linearly with rpm. A 2.2 kW spindle at 12,000 rpm gives about 1.1 kW. That is the standard VFD/induction-motor behaviour; I have not sourced it here.
- **[derived] The DC "500 W" rating is input, not shaft output.** The quoted torques are "peak" (stall). For a brushed DC motor, maximum mechanical power ≈ T_stall·ω₀/4:
  - 0.6 N·m at 12,000 rpm (1257 rad/s) → about 190 W;
  - 0.4 N·m (300 W class) → about 125 W;
  - 0.5 N·m (400 W class) → about 157 W.

  Catalog parts should carry rated_input_W and an estimated shaft_W separately.
- **Length ambiguity on 80 mm spindles.** 213/215 mm likely excludes the nut and the cable connector; 230/240 mm likely includes the nose and nut. Store body_length and overall_length separately, and treat both as [typical].
- **Mass for Z-axis sizing:**
  - 52 mm DC: about 1.0–1.4 kg;
  - 65 mm VFD: about 2–3 kg;
  - 80 mm 2.2 kW: about 5.3–5.4 kg, which is why Carbide 3D bundles a gas strut;
  - trim routers: 1.4–1.9 kg.
- **Bearing families.** 80 mm spindles use 7005 (25 × 47 × 12) front pairs plus 7002 (15 × 32 × 9) rear. 65 mm spindles use 7002 front and 7000 (10 × 26 × 8) rear. The bearing dimensions are standard ISO 7000-series sizes; only the 7005 size is sourced, in §6.

### Gaps
- No source gives the nose length of 52/65/80 mm spindles: body front face to collet-nut face. Nor does any give the nut OD fitted to the 52 mm DC spindles. The listing's "chuck part Ø ~16 mm" matches an ERM11 mini nut (§3), but that rests on a snippet.
- No Changsheng/Jianken/Huanyang manufacturer datasheet PDF with a drawing was retrievable. mycncuk's "Drawing of water cooled spindle" thread returned 503.
- No 55 mm hobby spindle data found.
- No rated continuous current or efficiency was published for the DC spindles.

---

## 3. The ER collet system (ER11, ER16, ER20): clamping ranges, nut OD and length, nose, runout

### Takeaway
ER collets (DIN 6499 / ISO 15488) are an 8° (16° included) taper collet; the taper angle itself is not sourced here. The key data come from the REGO-FIX catalog [maker data]:

| ER size | Clamping range | Collapse per collet | Standard nut | Mini (ERM) nut |
|---|---|---|---|---|
| ER11 | 0.5–7.0 mm | 0.5 mm | Ø19 × 11.3 mm, M14×0.75 | Ø16 × 12.0 mm, M13×0.75 |
| ER16 | 0.5–10 mm | 1 mm from 2 mm up | Ø28 × 17.5 mm, M22×1.5 | Ø22 × 18.4 mm, M19×1.0 |
| ER20 | 0.5–13 mm | 1 mm | Ø34 × 19.0 mm, M25×1.5 | Ø28 × 19.0 mm, M24×1.0 |

Runout: DIN Form B allows 15 µm (1–10 mm bores) or 20 µm (10–26 mm). REGO-FIX standard collets are ≤10 µm; ultra-precision (UP) collets are ≤5 µm.

The Chinese "ER20-A" nut on 80 mm spindles is the M25×1.5 standard-thread type, about 35 mm OD with a 30 mm wrench. The "ER11-A" nut is M14×0.75, 19 mm OD.

### Cited Findings

**Clamping ranges, metric [maker data]** — [REGO-FIX ER System catalog COL1125](https://www.productivity.com/wp-content/uploads/2020/04/Rego-Fix-_ER_System-3-25-20-Interactive.pdf)
- ER11: collets 1.00–0.50, 1.25–0.75, 1.50–1.00 … in 0.5 mm steps up to 7.00–6.50 mm. Each collet collapses 0.5 mm.
- ER16: 1.00–0.50, 1.50–1.00, then 2.00–1.00, 2.50–1.50 … up to 10.00–9.00 mm. That is 1.0 mm collapse from the 2 mm collet up.
- ER20: 1.00–0.50, 1.50–1.00, 2.00–1.00 … up to 13.00–12.00 mm, in 0.5 mm steps with 1.0 mm collapse.

**Inch collets [maker data]** — same catalog
- ER11 1/8 in: 3.18–2.68 mm; ER11 1/4 in: 6.35–5.85 mm.
- ER16 1/8 in: 3.18–2.18; ER16 1/4 in: 6.35–5.35; ER16 3/8 in: 9.53–8.53.
- ER20 1/4 in: 6.35–5.35; ER20 3/8 in: 9.53–8.53; ER20 1/2 in: 12.70–11.70.

**Concentricity (TIR) [maker data]** — same catalog, measured at gauge length L from the collet face.

| Bore d | L | DIN 6499 / ISO 15488 Form B | REGO-FIX ER | REGO-FIX ER-UP |
|---|---|---|---|---|
| 1.0–1.6 mm | 6 mm | 0.015 mm | 0.010 mm | 0.005 mm |
| 1.6–3 mm | 10 mm | 0.015 mm | 0.010 mm | 0.005 mm |
| 3–6 mm | 16 mm | 0.015 mm | 0.010 mm | 0.005 mm |
| 6–10 mm | 25 mm | 0.015 mm | 0.010 mm | 0.005 mm |
| 10–18 mm | 40 mm | 0.020 mm | 0.010 mm | 0.005 mm |
| 18–26 mm | 50 mm | 0.020 mm | 0.010 mm | 0.005 mm |
| 26–34 mm | 60 mm | 0.025 mm | 0.015 mm | 0.010 mm |

Microbore collets: 0.0002 in (6 µm).

**Nut dimensions [maker data]**: A = OD, B = length, C = thread — same catalog.
- Hi-Q/ER (standard, hex and spanner):
  - ER11: 19 × 11.3 mm, M14×0.75;
  - ER16: 28 × 17.5, M22×1.5;
  - ER20: 34 × 19.0, M25×1.5;
  - ER25: 42 × 20.0, M32×1.5;
  - ER32: 50 × 22.5, M40×1.5.
- Hi-Q/ERM (mini, "minimal external diameter"):
  - ERM11: 16 × 12.0, M13×0.75;
  - ERM16: 22 × 18.4, M19×1.00;
  - ERM20: 28 × 19.0, M24×1.00.
- ER MS (ground, for up to 80,000 rpm):
  - ER11 MS: 16 × 11.5, M13×0.75;
  - ER16 MS: 22 × 17.8, M19×1.0;
  - ER20 MS: 28 × 19.0, M24×1.0.

**Recommended nut tightening torque [maker data]**, ft·lb with N·m in brackets — same catalog.
- Standard Hi-Q nut:
  - ER11 3.0–7.0 mm: 20 (27);
  - ER16 5–10 mm: 40 (54);
  - ER20 1.5–6.5 mm: 25 (34);
  - ER20 7–13 mm: 60 (81).
- Mini Hi-QM nut:
  - ER11 3–7 mm: 12 (16);
  - ER16 4–10 mm: 18 (24);
  - ER20 1.5–13 mm: 21 (28).
- "The maximum torque must not be more than 25% above the recommended tightening torque."

**Collet body and holder geometry**
- Collet overall length (DIN 6499): ER11 18 mm, ER16 27.5 mm, ER20 31.5 mm, ER25 34 mm, ER32 40 mm. — [Kennametal ER standard collets](https://kennametal.com/hu/en/products/p.er-standard-collets-metric.1025778.html) [snippet; page is JS-rendered]
- Another listing gives the ER16 collet as "17 x h.28 mm" and the ER20 collet as "21 x h.31 mm" (OD × length). — [Amastone ER collet systems](https://amastone.com/?p=11525) [snippet]
- Holder side [community reference table, unsourced]:

  | Size | Taper OD | Bore | Min bore length | Thread | Thread length |
  |---|---|---|---|---|---|
  | ER11 | 11 mm | 8 mm | 17 mm | M14×0.75 | 8 mm |
  | ER16 | 16 mm | 11 mm | 22 mm | M22×1.5 | 12 mm |
  | ER20 | 20 mm | 14 mm | 27 mm | M25×1.5 | 13 mm |

  Source: [cgtk ER collet dimensions](https://www.cgtk.co.uk/metalwork/data/er)

**Chinese spindle nut naming**
- ER11 "A type": M14×0.75, Ø19 mm, about 14 mm tall, hex. — [Penn Tool, A-type M14×0.75 ER-11 nut](https://www.penntoolco.com/precise-a-type-m14-x-0-75-er-11-bearing-type-collet-chuck-nut-3900-0654); [MariTool ER11 nut](https://www.maritool.com/p80/er11-collet-nut/product_info.html), "0.748 in" OD [snippet]
- ER20 A: Ø35 mm, M25×1.5. ER20 M: Ø28 mm, M24×1. — [search summary of nut listings](https://forum.langmuirsystems.com/t/mr1-er20-collet-nut-issue-solved/30457/2) [snippet; the originating page was not verified]
- The Sienci 80 mm spindles use "ER20-A, M25x1.50mm". — [Sienci](https://resources.sienci.com/?p=22503) [vendor]

**Non-DIN 8 mm ER11 collet**
- Carbide 3D sells ".25 in, .125 in, 8mm" variants of its "ER-11 Collet and Nut". It says an 8 mm shank fits "all ER-11, ER-16, and ER-20 spindles". — [Carbide 3D ER-11 collet and nut](https://shop.carbide3d.com/products/er-11-collet-and-nut); [#211 8 mm endmill](https://shop.carbide3d.com/products/211-8mm-endmill-cutter) [vendor]. This conflicts with REGO-FIX's ER11 table, which ends at 7.0 mm.

### Inferences
- **Catalog modelling of a collet nut.** Use a cylinder of OD A and length B (table above), coaxial with the tool axis.
  - The nut is threaded onto the spindle nose.
  - The collet face sits roughly flush with or slightly recessed in the nut face. The catalog's L1/L2 columns probably encode this, but I could not confirm their meaning from the extracted text.
  - In practice, take the **nut front face as the tool-length datum** (z = 0) and add stickout downwards.
- **Nut OD by spindle class [derived]:**
  - 52 mm DC: ERM11 Ø16 or ER11-A Ø19;
  - 65 mm: ER11 (Ø16/19) or ER16 (Ø22/28);
  - 80 mm: ER20-A, about Ø34–35 mm.

  This sets the minimum dust-shoe and clearance bore around the tool.
- **Shank coverage:** ER11 covers 1/8 in, 1/4 in, 3 mm and 6 mm. ER16 adds 3/8 in, 8 mm and 10 mm. ER20 adds 1/2 in and 12 mm. This is why 80 mm ER20 spindles are the step up for 1/2 in-shank cutters (Carbide 3D's stated reason in §2).

### Gaps
- Collet overall lengths rest on a Kennametal search snippet; the page is JS-rendered. The DIN 6499 standard itself was not consulted.
- The meaning of REGO-FIX's L1/L2 columns (e.g., Hi-Q/ER11 L1 4.9–6.6 mm) was not confirmed. They likely give the collet-face position relative to the nut face, which matters for exact tip position.
- Dimensions of the Chinese "ER20-UM" style nut were not found from a reliable source.

---

## 4. End mills for routers: shanks, flute and overall lengths, stickout, flute count by material, tip below the nut

### Takeaway
Hobby router cutters cluster into three families:
- **1/8 in shank, 1.5 in (38.1 mm) OAL**, with 1/32–1/8 in cutting diameters and 1/16–1/2 in flute length;
- **1/4 in shank, 2.5 in (63.5 mm) OAL**, with 3/8–1 in flute length;
- **8 mm shank, 75 mm OAL**, with 26 mm flute length.

Single-flute ("O-flute") cutters are the plastic/aluminium choice. Two and three flutes are general purpose, and down-cut is for laminates and wood top-face finish.

Insertion rules from manufacturers' manuals:
- Bosch: at least 20 mm of shank.
- DeWalt: bottom out, then back off 1.6 mm.
- Makita: "all the way into the collet cone".
- Community practice: about 1.5–3 mm gap at the bottom, no flutes inside the collet, at least 1/2–3/4 in engaged.

### Cited Findings

**Carbide 3D cutter catalog [vendor data]**, values from the product spec tables (in inches; mm conversions in the Inferences).

| # | Type | Shank | Cut dia | Cutting length | OAL | Flutes | Materials listed | Source |
|---|---|---|---|---|---|---|---|---|
| 102 | flat | 0.125 | 0.125 | 0.5 | 1.5 | 2 | wood, Al, plastic, brass, Cu | [#102](https://shop.carbide3d.com/products/102-125-end-mill-cutter) |
| 101 | ball | 0.125 | 0.125 (r 0.0625) | 0.5 | 1.5 | 2 | | [#101](https://shop.carbide3d.com/products/101-125-ball-cutter) |
| 112 | flat | 0.125 | 0.0625 | 0.25 | 1.5 | 2 | | [#112](https://shop.carbide3d.com/products/112-0625-end-mill-cutter) |
| 122 | flat | 0.125 | 0.0312 | 0.0625 | 1.5 | 2 | | [#122](https://shop.carbide3d.com/products/122-0312-end-mill-cutter) |
| 274Z | single flute, ZrN | 0.125 | 0.125 | 0.5 | 1.5 | 1 | wood, Al, plastic, brass, Cu | [#274Z](https://shop.carbide3d.com/products/274z-125-single-flute-zrn) |
| 282Z | single flute, ZrN | 0.125 | 2 mm (0.0787) | 0.26 | 1.5 | 1 | | [#282Z](https://shop.carbide3d.com/products/282z-2mm-single-flute-zrn) |
| 201 | flat | 0.25 | 0.25 | 0.75 | 2.5 | 3 | wood, Al, plastic, brass, Cu | [#201](https://shop.carbide3d.com/products/201-25-end-mill-cutter) |
| 202 | ball | 0.25 | 0.25 (r 0.125) | 0.75 | 2.5 | 2 | | [#202](https://shop.carbide3d.com/products/202-25-ball-cutter) |
| 251 | down-cut flat | 0.25 | 0.25 | 0.75 | 2.5 | 2 | wood, plastic only | [#251](https://shop.carbide3d.com/products/251-25-downcut-flat-cutter) |
| 205E | flat | 0.25 | 0.25 | 1.0 | 2.5 | 2 | | [#205E](https://shop.carbide3d.com/products/205e-250-end-mill-cutter) |
| 203Z | stub flat, ZrN | 0.25 | 0.25 (corner r 0.005) | 0.375 | 2.5 | 3 | | [#203Z](https://shop.carbide3d.com/products/203z-250-end-mill-cutter-zrn) |
| 278Z | single flute, ZrN | 0.25 | 0.25 | 0.75 | 2.5 | 1 | wood, Al, plastic, brass, Cu | [#278Z](https://shop.carbide3d.com/products/278z-25-single-flute-zrn) |
| 211–214 | 8 mm flat/ball/rougher/compression, ZrN | 8 mm | 8 mm | 26 mm | 75 mm | 2–3 | | [#211](https://shop.carbide3d.com/products/211-8mm-endmill-cutter), [#214](https://shop.carbide3d.com/products/214-8mm-compression-cutter) |

- Carbide 3D recommends the 8 mm series only with its VFD spindles, "not ... with a Carbide Compact Router or a Nomad". — [#211](https://shop.carbide3d.com/products/211-8mm-endmill-cutter)
- The #251 down-cut is "ideal to cut laminates and wood without tearing out the top side", and "Care must be used to have adequate chip evacuation". — [#251](https://shop.carbide3d.com/products/251-25-downcut-flat-cutter)

**Other makers**
- Amana 46102: solid carbide spiral plunge up-cut, 1/4 in diameter × 3/4 in cutting height × 1/4 in shank — [CNC Router Store, Amana 46102](https://www.cncrouterstore.ca/products/46102-solid-carbide-spiral-plunge) [snippet]
- Amana 46322: single-flute compression for solid wood, 1/4 in diameter × 7/8 in × 1/4 in shank — [EOA Saw, Amana 46322](https://www.eoasaw.com/shop/46322) [snippet]
- Onsrud 63-700 series: single-edge spiral "O" flute, designed for plastics (acrylic and soft plastics), also used as a general-purpose cutter on wood and aluminium sheet — [Signmedia, Onsrud 63-700](https://signmedia.ca/products/Onsrud63700SeriesRouterBits1) [snippet]. The 63-400 series is a single-flute upcut "for soft aluminum" — [CNC Router Store, Onsrud 63-400](https://www.cncrouterstore.ca/products/onsrud-63-400-series-solid-carbide-upcut-for-soft-aluminum-coated-router-bit-single-flute) [snippet]

**Insertion and stickout**
- Bosch GOF 20-12 manual [maker data]: "The shank of the router bit must be immersed at least 20 mm into the collet." Spanners: 17 mm and 24 mm across flats. — [Bosch GOF 20-12 online manual](https://www.bosch-pt.com.ph/manuals/professional/ph/en/online-manual/200638923/en-GB/4541528459.html). This is a larger Bosch router, not the Colt/GKF, but it is a manufacturer rule.
- DeWalt DWP611/DCW600 [maker data]: insert "as far as it will go and then pull it out about 1/16 in (1.6 mm)". — [DWP611 manual](https://assets.dewalt.com/GLOBALBOM/QU/DWP611/1/Instruction_Manual/EN/N336740_DWP611.pdf)
- Makita [maker data]: "Insert the bit all the way into the collet cone"; "Do not tighten the collet nut without inserting a bit, or the collet cone will break". — [Makita manual](https://cdn.makitatools.com/apps/cms/doc/prod/RT0/647d7eb3-3b81-48d3-b5c1-3ae0fe4e121d_RT0701C_IM.pdf)
- Carbide 3D forum [community]:
  - "~80% collet engagement, no flutes inside";
  - at least 1/2–3/4 in of shank in the collet;
  - "1/16 in to 1/8 in clearance" between the tool top and the spindle shaft bottom;
  - one heuristic puts the flutes below the nut by "the same distance as the thickness of the tool";
  - minimise stickout, since stiffness falls steeply with length.

  Source: [Carbide 3D forum, end mill depth into the collet](https://community.carbide3d.com/t/how-to-set-the-end-mill-depth-into-the-collet/92070)
- [snippet] Leave "a mm or 2 of room" because "the collet moves upwards slightly as it tightens". — [Carbide 3D forum, Sweepy 2.0 insertion](https://community.carbide3d.com/t/how-far-to-insert-the-endmill-into-the-router-with-the-sweepy-dust-2-0-dustboot/69445)
- [snippet, retail Q&A] "A minimum of 3/4 in of shank should be inserted". Festool recommends 1 in. — [ToolsToday answers](https://answers.toolstoday.com/6594379/When-inserting-a-new-bit-in-the-router-how-far-in-does-it-need-to-be)

### Inferences
- **[derived] Metric equivalents:**
  - 1/8 in families: shank 3.175 mm, OAL 38.1 mm, flute length 12.7 mm (#102) or 6.35 mm (#112).
  - 1/4 in families: shank 6.35 mm, OAL 63.5 mm, flute length 19.05 mm (#201) or 25.4 mm (#205E); stub 9.5 mm (#203Z).
- **[derived] Typical tip-below-nut (stickout) for catalog defaults.** Stickout ≈ OAL − insertion. Insertion is bounded by:
  - the collet length (ER11 18 mm, ER16 27.5 mm, ER20 31.5 mm);
  - the shank length (OAL − flute length);
  - a 1.5–3 mm bottom gap.

  Examples:
  - 1/4 in #201 in ER11: insertion about 18 mm → **stickout ≈ 45 mm**, of which 19 mm is flutes and about 26 mm exposed shank.
  - Same cutter in a Makita stock collet: Bosch's ≥20 mm rule gives stickout ≤ 43.5 mm.
  - 1/8 in #102: shank only 38.1 − 12.7 = 25.4 mm. With about 15–18 mm inserted, **stickout ≈ 20–23 mm**. Flutes must stay out of the collet.
  - 8 mm #211 in ER16/ER20: shank 75 − 26 = 49 mm; inserting 27.5–31.5 mm gives **stickout ≈ 44–48 mm**.

  So a catalog cutter needs (shank_d, cut_d, flute_len, oal, flutes, end shape). The holder needs (collet_len, max_insert). Tool tip z = nut_face_z − (oal − insert).
- **Flute count by material** (from the vendor material tags and Onsrud's positioning):
  - 1 flute (O-flute, ZrN): plastics and aluminium; best chip clearance at router rpm.
  - 2 flutes: general wood, plastic and aluminium.
  - 3 flutes: wood and hardwood finishing, aluminium at low chip load.
  - Down-cut: laminates and plywood top face.

  Carbide 3D tags most of its cutters for all materials, so this is practice, not a hard rule.

### Gaps
- No Harvey/Amana/Onsrud catalog PDF was read directly. Amana and Onsrud dimensions are from search snippets.
- No manufacturer gives a numeric "maximum stickout" rule (e.g. ≤ 3–4 × D) for router cutters. That rule is common lore, but no source was found here.
- Chip-load and feed tables were out of scope and not collected.

---

## 5. Spindle and router mounts: how 52/65/80 mm bodies are clamped, bolts, clamp length, hole patterns

### Takeaway
Hobby mounts are almost all one-piece aluminium blocks with a bored hole and one split slot, pinched by two clamp bolts across the slot.
- M6 clamp bolts are typical: Carbide 3D uses 2 × M6 at 7 N·m on the 65 mm router.
- Clamp (block) thickness, which sets the clamp-band length, is about 36–40 mm for 65 mm mounts.
- Cast "spindle holder" clamps for 80 mm are about 80 mm tall.

Hole patterns are not standardised. Examples: Onefinity 38 × 25 mm M5 (65 mm) and 38 × 38 mm (80 mm); Carbide 3D HDZ widest spacing about 95 mm; Ooznest 20 mm grid; many generic blocks 100 mm.

### Cited Findings
- **Carbide 3D HD 65 mm mount [vendor data]:** "2 x M6 40mm (Mounting top) 2 x M5 40mm (Mounting bottom) 2 x M6 30mm (for spindle clamping) 1 x m6 16mm grub (… used to open the mount, when spindle is fitted it should be removed)". — [Carbide 3D HD 65 mm mount](https://shop.carbide3d.com/products/shapeoko-hd-65mm-spindle-mount)
- **Carbide 3D HD 69 mm mount [vendor data]:** 2 × 40 mm M6 mounting screws, 2 × 40 mm M5 mounting screws, 2 × 25 mm M6 clamping screws, 1 × M6 grub to open the mount. — [Carbide 3D HD 69 mm mount](https://shop.carbide3d.com/products/shapeoko-hd-69mm-spindle-mount)
- **Carbide 3D HD 80 mm mount for HDZ [vendor data]:** 4 × 40 mm M6 bolts, 2 × 20 mm M6 bolts, an 18 mm M6 grub "used to open the mount when inserting a spindle", and "2 x M5 (25mm apart) mounting points for air blast". — [Carbide 3D HD 80 mm mount](https://shop.carbide3d.com/products/shapeoko-hd-80mm-spindle-mount)
- **Carbide 3D 80 mm mount, Shapeoko 5 Pro [vendor data]:** "4x M6 x 35mm bolts"; "Includes dovetail accessory mount". — [Carbide 3D 80 mm mount S5](https://shop.carbide3d.com/products/80mm-spindle-mount-s5)
- **Clamp torque [vendor data]:** "7Nm of torque on the two clamping screws" (65 mm Compact Router). — [Carbide 3D docs](https://carbide3d.com/hub/docs/carbide-compact-router/)
- **Carbide 3D 65 mm mount envelope [community, Carbide 3D staffer William Adams]:** "Width: ~120mm, Depth: ~90mm, Height: ~40mm". The HDZ hole pattern's widest spacing is about 95 mm. — [Carbide 3D forum, 80 mm mount for HDZ dimensions](https://community.carbide3d.com/t/80mm-spindle-mount-for-the-hdz-dimensions/69556)
- **SainSmart Genmitsu holders [vendor data]:** 65 mm version "88x91x36mm"; 69 mm version "88x98x36mm"; aluminium; installs with "just 4 screws". — [SainSmart 65 mm spindle holder](https://sainsmart.com/products/65mm-diameter-aluminum-spindle-holder-mount-for-4040-pro-cnc-machine-v2-z-axis-assembly)
- **Ooznest WorkBee 65 mm mount [vendor data]:** clamping diameter 65 mm, 8 fixing points at 20 mm spacing, anodised aluminium, 706.3 g. — [Ooznest 65 mm WorkBee router mount](https://ooznest.co.uk/65mm-workbee-router-mount)
- **Onefinity mounts [community]:** 65 mm mount holes A1 = 38 mm, B1 = 25 mm, M5, threaded through ("an M5X12mm … I could just barely feel it on the inner surface"), ±1 mm. The 80 mm mount "looks to be 38 mm for both A1 and B1". Onefinity offers 65 mm and 80 mm mounts. — [Onefinity forum, hole pattern for 65 mm mount](https://forum.onefinitycnc.com/t/hole-pattern-for-65mm-spindle-mount/11211)
- **Sienci LongMill [snippet]:** a 65 mm mount ships with all LongMills; 52, 71 and 80 mm mounts are also offered. — [Sienci FAQ](https://sienci.com/faq/lm-faq/what-router-should-i-get-and-what-size-router-mount-do-i-need/)
- **OpenBuilds [snippet]:**
  - 65 mm spindle mounts are "keyed to fit OpenBuilds type c-beam extrusions" with two 11 mm through holes for air/coolant — [OpenBuilds 65 mm spindle mounts](https://openbuilds.com/projectresources/65mm-diameter-spindle-mounts-for-c-beam-extrusion.289/).
  - Many look-alike generic mounts have 100 mm hole spacing — [OpenBuilds forum post](https://builds.openbuilds.com/goto/post?id=86941).
  - Bracket bores exist at 52, 65, 71 and 80 mm — [Makerstore spindle bracket](https://makerstore.cc/product/brac-spindle/).
- **Generic cast 80 mm clamp [snippet/typical]:** RATTMMOTOR 80 mm cast aluminium bracket for 1.5/2.2 kW, about 5.83 × 3.07 × 3.15 in (148 × 78 × 80 mm). — [desertcart listing](https://www.desertcart.com.cy/products/56261642)
- **43 mm Euro neck:** "Eurospannhals 43 mm" is the consumer drill-stand standard — [toom, Bohrmaschinenhalter Eurospannhals 43 mm](https://toom.de/p/bohrmaschinenhalter-eurospannhals-43-mm/1751326) [snippet]. Kress specifies the collar as Ø43 −0.02/−0.15 over 24 mm — [DamenCNC drawing](https://www.damencnc.com/userdata/file/3246-3_AMB_(Kress)_800_FME-Q_(230VAC)_2D_Dimensions.pdf).

### Inferences
- **Catalog model of a mount.** A rectangular block about 1.4–1.85 × D wide, with a bore of D (52/65/69/71/80) and a split slot. Two M6 clamp bolts cross the slot tangentially, an M6 jack/grub opens it, and a back face carries 4 mounting holes (M5/M6). Default sizes, all [typical/derived from the vendor numbers above]:
  - 65 mm: about 88–120 W × 36–40 H mm;
  - 80 mm: about 148 W × 80 H mm cast, or about 120 × 50 machined.
- **Clamp band length.** Mount heights are 36–40 mm for 65 mm routers and about 80 mm for cast 80 mm clamps. The Kress Euro collar is 24 mm, so its mount must be ≤24 mm thick or the body must stand off. For an aicad check: the router's cylindrical clamp band must be ≥ the mount height, and the nose and nut must clear the mount bottom.
- **[derived] Clamp force sanity.** An M6 bolt at about 7 N·m gives roughly F ≈ T/(0.2·d) ≈ 5.8 kN per bolt, using the common nut factor K ≈ 0.2. K is a textbook value I have not sourced here. Two bolts give about 12 kN of pinch. That is enough to resist cutting forces of tens of newtons, so the clamp's stiffness and the body length clamped matter more than its strength.

### Gaps
- No manufacturer drawing of a standard 52/65/80 mm cast spindle holder, with hole pattern, bore tolerance and bolt sizes, was retrievable. Makerstore and OpenBuilds pages were blocked (403/DNS), and DamenCNC search returned nothing.
- No source gives a recommended clamp length as a fraction of body length (e.g., clamp ≥ 1 × D) for hobby spindles.

---

## 6. Spindle radial/bearing stiffness and runout

### Takeaway
No published radial stiffness was found for any trim router or hobby spindle.

Bearing catalogs give the 7005 angular-contact pair used in 80 mm spindles. NTN 7005UCG/GNP4 has radial rigidity of 222.8 N/µm and axial rigidity of 41.5 N/µm at 78 N preload.

That bearing figure is much stiffer than the tool itself. A 1/4 in carbide shank at 25 mm stickout is about 9 N/µm (assumed E), and a 1/8 in at 25 mm about 0.6 N/µm. **The cutter's overhang, not the spindle bearings, dominates tip stiffness** at hobby scale.

Runout:

| Source | Runout |
|---|---|
| Collet alone (REGO-FIX / DIN 6499) | 5–15 µm |
| Chinese 80 mm spindles (stated) | 5–10 µm |
| 52 mm DC spindles (stated) | 10–50 µm |
| Makita trim router, stock 1/4 in collet (community) | about 38 µm |

### Cited Findings
- **NTN 7005UCG/GNP4 [maker data, NTN-SNR e-shop]:**
  - d 25, D 47, B 12 mm;
  - contact angle 15°, P4;
  - C 13.6 kN, C₀ 8 kN;
  - GN preload 0.078 kN;
  - radial rigidity 222.8 N/µm, axial rigidity 41.5 N/µm;
  - grease limit 32,500 rpm, oil limit 52,100 rpm;
  - 0.079 kg.

  Source: [NTN-SNR 7005UCG/GNP4](https://eshop.ntn-snr.com/en/product/7005UCG_GNP4-NTN/7005UCG-GNP4). It is not stated whether the rigidity is per bearing or per DB pair.
- **7005C DB/DF axial rigidity vs preload [snippet, attributed to a FAG B7005-C-T-P4S datasheet; the PDF download returned HTML]:** EL 30 N → 24 N/µm; L 58 N → 32 N/µm; M 148 N → 48 N/µm. — [kugellager-express B7005-C-T-P4S datasheet](https://www.kugellager-express.de/Informationen/Datenblaetter/B7005-C-T-P4S-UL-EN.pdf)
- **Bearings in hobby spindles:**
  - 80 mm 2.2 kW: "P4 DT 7005 (2pcs), P4 DT 7002 (2pc)" — [RatRig](https://ratrig.com/products/spindle-kit-80mm-2-2kw-spindle-with-huanyang-vfd-collet-set-water-cooled) [vendor]; "2*7005DB P4" — [Mekanika](https://www.mekanika.io/shop/vfd-spindle-22kw-4317) [vendor].
  - 65 mm 800 W: "2×7002C P4 DT & 2×7000C P4 DT" — [ubuy listing](https://www.ubuy.com.ph/product/M5R3BTERC-800w-220v-er11-65mm-water-cooled-spindle-motor-kit-with-er11-collet-nut-and-4-bearings-speed-24000rpm-400hz-for-cnc-engraving-milling-machine) [snippet].
  - Kress 800 FME: "Motor flange made of steel with double bearing" — [DamenCNC](https://www.damencnc.com/en/amb-kress-800-fme-q-230vac/a5) [vendor].
- **Stated spindle runout:**
  - 80 mm 2.2 kW: 0.01 mm, "Coaxality 0.025 mm" — [RatRig](https://ratrig.com/products/spindle-kit-80mm-2-2kw-spindle-with-huanyang-vfd-collet-set-water-cooled); "Less than 0.005mm" — [Probotix](https://www.probotix.com/wiki/index.php/Category:Spindles_and_VFDs).
  - 52 mm DC: 0.01–0.04 — [SainSmart](https://www.sainsmart.com/products/genmitsu-cnc-lathe-air-cooled-300w-spindle-motor-with-power-converter); 0.01–0.03 mm — [VXB](https://vxb.com/products/beefy-500w-cnc-spindle-motor-with-er11-chuck-52mm); 0.03–0.05 mm — [Tindie](https://tindie.com/products/topdirect2023/cnc-spindle-motor-kit-500w-spindel-power-supply).
- **Collet runout:** DIN 6499 Form B 15 µm (≤10 mm bores); REGO-FIX ER 10 µm, ER-UP 5 µm. — [REGO-FIX catalog](https://www.productivity.com/wp-content/uploads/2020/04/Rego-Fix-_ER_System-3-25-20-Interactive.pdf)
- **Trim routers, measured [community]:**
  - Makita stock 1/4 in collet about 0.0015 in (38 µm);
  - 1/8 in adapter 0.0045–0.006 in (114–152 µm);
  - 1/8 in precision collet 0.0015–0.003 in (38–76 µm).

  Sources: [Sienci blog](https://sienci.com/2020/12/22/1-8-precision-collet-for-makita-rt0701-routers-now-available/); [Sienci forum](https://forum.sienci.com/t/makita-router-shaft-runout-problem/13764)
- **[community] Stickout dominates rigidity:** a forum poster's numbers compare 0.4 in vs 1.0 in stickout as 31.54 lbf vs 3 lbf for the same deflection. — [Carbide 3D forum](https://community.carbide3d.com/t/how-to-set-the-end-mill-depth-into-the-collet/92070)

### Inferences
- **[derived] Tool cantilever stiffness**, k = 3EI/L³ with I = πd⁴/64. This uses an *assumed* E ≈ 600 GPa for cemented carbide; the value is not sourced here. It treats the shank as a solid cylinder, so the fluted section is weaker.
  - 1/4 in (6.35 mm), L = 25 mm → about 9.2 N/µm;
  - 1/4 in, L = 45 mm (the #201 default stickout from §4) → about 1.6 N/µm;
  - 1/8 in (3.175 mm), L = 12 mm → about 5.2 N/µm;
  - 1/8 in, L = 25 mm → about 0.6 N/µm;
  - 8 mm, L = 30 mm → about 13 N/µm.

  The L³ law also explains the forum's 0.4 vs 1.0 in comparison: the ideal ratio is about 15.6×, and the reported ratio is about 10.5×.
- **Bearing vs tool.** The 7005 bearing figure (about 220 N/µm radial) is 1–2 orders of magnitude stiffer than the tool. For aicad's purposes, spindle stiffness can be a single parameter, default "≫ tool", with the tool and the machine frame (see the E1 frame-strength notes) as the compliance. Trim-router bearings are smaller deep-groove types (not sourced), so their stiffness is lower, but it is still unpublished.
- **[derived] Runout budget for a catalog check:**
  - 80 mm ER20 spindle: about 0.01–0.02 mm (spindle 5–10 µm + collet 10–15 µm);
  - 52 mm DC: about 0.02–0.05 mm;
  - Makita stock: about 0.04 mm, rising to about 0.1–0.15 mm with a 1/8 in reducer sleeve.

  These numbers help explain tiny cutters (≤1/16 in) breaking on routers.

### Gaps
- No measured or published radial stiffness (N/µm at the nose) for Makita, DeWalt, Kress or any Chinese 52/65/80 mm spindle.
- The FAG 7005 preload/stiffness table rests on a search snippet. Whether NTN's figures are per bearing or per pair is unconfirmed.
- No source gave the bearing types inside Makita or DeWalt trim routers.
