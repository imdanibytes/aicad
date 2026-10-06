# Conventions: a printed handlebar clamp for a round bike light

Date: 2026-10-06
Purpose: the m2e task `bike_light_mount`'s research: how a light is conventionally clamped to a 31.8mm ("oversize") handlebar beside the stem (the bar's size and what shares the space there, the clamp's style, its screws and nuts, protecting the bar, holding and aiming a tube-shaped light), what a road's shocks ask of it, and how PETG must be printed to carry a clamp's hoop load, so the reference's must-haves rest on sources and not on memory. Never shown to an agent.

Method: handlebar standards read as web pages (Sheldon Brown's crib sheet, BikeGremlin, Park Tool), a bar maker's page (Thomson) and a shim maker's (Ti Cycles) for the clamp area, with search listings for pages that refused the fetch tool; handlebar and stem makers' fitting instructions (Renthal, OneUp) for torque and edges; commercial light brackets (Busch & Müller, via René Herse; Exposure, Lezyne and Supernova via search listings); the German lighting rule StVZO §67 via a lighting analyst's page and TOUR's aiming guide; two vibration studies (Viellehner and Potthast, ISBS 2023; Kirkwood et al., J Sci Cycling 2019, read as text); Prusament PETG's technical data sheet (read as text); CNC Kitchen's insert and nut tests; Filamentspecs on creep in bolted prints; nut dimensions (ISO 4032, ISO 7040, via fastener tables); Loctite on plastics; the torque-preload relation (Mechcodex). Claims backed by only one source are marked **(single source)**; a number with no source is marked `typical` with its reasoning.

---

## Conventional structure

- **A ring round the bar, a holder for the light on top of it.** Commercial light brackets are a metal or plastic band round the bar with the light's holder on it (Busch & Müller's aluminium bracket, 40g, for 25.4 to 31.8mm bars; Exposure's bracket with shims and rubber strips; Lezyne's aluminium bar mount with a composite cradle). A torch-style light sits in a cradle or a second band, pointing forward, its axis square to the bar (the bracket pages above; the printed flashlight mounts on Printables hold the torch in a cradle with a strap).
- **The band goes on from the side, not over the bar's end.** The grips, levers and bar tape stay on, so the band is either two halves screwed together at both sides (like a stem's faceplate: OneUp and Thomson stems clamp the bar with a separate faceplate and screws) or a hinged band closed by one screw (Supernova's universal mount is hinged, via search; the Printables flashlight mount pins its hinge with an M4 × 35mm bolt and closes with an M4 or M5 screw, via search).
- **A grippy, soft layer between band and bar.** Exposure's bracket comes with rubber strips (via search); Lezyne's has molded rubber shims that "add grip" and take up smaller bars (via search); Ti Cycles' shims and B&M's bracket span 25.4 to 31.8mm with shims. Renthal: "All sharp edges must be removed" where a clamp touches the bar.
- **Screwed shut with a small machine screw and a nut that cannot fall off or work loose.** Light and accessory brackets close with an M4 or M5 screw or a thumbscrew (Lezyne's takes a 4mm hex key; the Printables mount M4 or M5, via search). In a print the nut sits in a hex pocket, or a heat-set insert takes the thread (CNC Kitchen).
- **Aimed by turning the band on the bar.** The band is round, so loosening it and turning it round the bar tilts the beam up or down; then it is tightened and checked so the light "cannot be turned when you touch it" (TOUR's aiming guide).

## Typical sizes

| What | Value | Source |
|---|---|---|
| The bar at the stem | 31.8mm (1-1/4in), "road oversized"; its grip or control area 23.8mm on drop bars | Sheldon Brown |
| Flat bars | 22.2, 25.4, 31.8 and 35mm at the clamp; measure "right where the stem will clamp" | Park Tool |
| Real diameter of a "31.8" bar | about 31.7 to 31.9mm; some bars marked 31.7 are larger than some marked 31.8, and bars are rarely truly round (Lennard Zinn, seen via search) | Velo Technical Q&A; BikeGremlin (31.7 to 31.8 by rounding) |
| The 31.8mm section's length | Thomson MTB bar: straight over 90mm, its clamp area 50mm (Trail) or 65mm (Downhill); Ti Cycles' wide shim needs 60mm of clamp area; Salsa road bars sell 100 or 120mm centre sections "for accessories" (via search) | Thomson; Ti Cycles; search listing |
| Stem clamp width | a faceplate up to 65mm wide (OneUp's maximum); a shim 45mm at the stem | OneUp; Ti Cycles |
| Room beside the stem on the 31.8 section | about 15 to 40mm each side: a 90 to 120mm section less a 40 to 65mm stem (`typical` arithmetic from the rows above) | worked |
| A tube-shaped bike light | Exposure Joystick: 30mm head, 112mm long, 93 to 105g (via search); the user's 25 × 90mm light is smaller, so about 60 to 100g (`typical`, scaled by volume) | road.cc, REI listings |
| A light bracket's weight | 40g (aluminium) | Busch & Müller via René Herse |
| Rubber for a liner | a road inner tube's butyl wall is 0.9mm (standard) or 0.6mm (lightweight) | Vittoria; Bontrager (via search) |
| M4 hex nut, ISO 4032 | 7mm across flats, 3.2mm thick | ISO 4032 table (Engineering Hardware; Wermac) |
| M4 nylon-insert lock nut, ISO 7040 | 7mm across flats, about 6mm tall | ISO 7040 table (via search; BelMetric) |
| M5 nylon-insert lock nut, ISO 7040 | 8mm across flats, 6.3mm tall | fasteners.eu |
| Clearance holes | ISO 273 medium: M4 4.5mm, M5 5.5mm; aicad's `clearance()` adds the printer's allowance (M4 normal 4.8mm by default) | ISO 273; `aicad catalog bolt` |

## Choices and decision rules

- **Two halves or a hinge, never a closed ring.** The band must go round a bar whose ends carry grips, levers and tape (Sheldon Brown: the bar steps down to 22.2 or 23.8mm outboard, so a 31.8 ring could not even slide in from the end). A two-piece band with a screw each side clamps evenly and is easy to print; a hinge with a steel pin and one closing screw is quicker to fit (Supernova; the Printables mount). A one-piece C that springs open over the bar would have to open by the whole bar's width: PETG's elongation at yield is about 5% (Prusament), so it would crack or take a set (`typical` reasoning).
- **The bore is sized from the bar plus the liner, and the halves never meet.** The bore is 31.8mm plus twice the liner's thickness, and the clamping faces (or the hinge's ears) keep a gap when tight, so the screw always pulls the band onto the bar and not face onto face (stems close until the faceplate's gap is even, OneUp; a gap of 1 to 3mm left on a printed band, `typical`, takes up a 31.7 to 31.9mm bar and a squashed liner).
- **A liner, not bare plastic on the bar.** A rubber strip (an inner tube's 0.9mm butyl wall) or the bracket's own rubber shim: it grips, takes up the bar's out-of-round, and stops a hard edge from scratching or notching the bar (Exposure, Lezyne via search; Renthal on sharp edges). Every edge of the bore is rounded or chamfered (Renthal), and no screw, nut or seam touches the bar.
- **Carbon bars:** accessory and control clamps on carbon bars stay at or under 5Nm (Renthal; OneUp 5Nm for a lever clamp), and a grit assembly compound is used where grip matters (Park Tool SAC-2); a printed band at about 1Nm (below) is far under that.
- **Screws and nuts in a print:** an M4 (or M5) socket screw through clearance holes, a washer under its head, into a nylon-insert lock nut (ISO 7040) in a hex pocket or a heat-set insert. CNC Kitchen's M3 tests in PETG: a nut in a pocket pulled out at 86kg (side pocket) to 166kg (bottom pocket), an insert at 119kg; inserts resist turning best (3Nm), and "1 Nm on an M3 bolt already results in more than 1500N" of preload. A nut pocket opening on the side away from the screw head, so the screw pulls the nut against its pocket's floor, is the stronger of the two pockets (CNC Kitchen).
- **Lock the nut mechanically, not with thread-locker.** Loctite 242's data says it is not recommended on thermoplastics "where stress cracking of the plastic could result" (via search; Chief Delphi's photographs of cracked ABS and polycarbonate); a nylon-insert lock nut keeps its grip without it (ISO 7040's prevailing torque). Vibration on the bar (below) is what loosens a plain nut.
- **Printed clamps relax: spread the load and re-check.** In a seven-day test, bolted PETG lost about 11.5% of its clamping force and PLA about 3% (Filamentspecs, citing a study) **(single source)**; the remedies are a larger washer or bearing face and more boss area. PETG is still the convention outdoors: PLA softens near 55 to 60°C (`typical`) where Prusament PETG's heat deflection temperature is 68°C (Prusament), and a dark bike in the sun gets hot.
- **The light's holder:** a cradle or second band sized from the light (25mm plus its liner), long enough that the light cannot rock in it, gripping it with the same rubber, with the lens and the switch or charging port left clear (the commercial cradles above; the printed mounts strap or clamp the torch's body, not its ends). Its axis is square to the bar, so the beam points straight ahead on the bar's straight section (Thomson's 31.8 section is "absolutely straight").
- **Aim:** the StVZO §67(3) rule puts the middle of the beam, 5m ahead, at half the height it leaves the lamp (the lighting analyst's page; TOUR: the cut-off "just below" the lamp's height on a wall 5m away). For a lamp about 1m up (`typical` bar height) that is about 5.7° down (atan(0.5/5)). A round band turned on the bar sets it; the light must not then move when touched (TOUR).
- **Print orientation:** layers are weaker than the line of plastic: Prusament PETG's interlayer adhesion is 18 ± 4MPa against a printed tensile yield of 47 to 50MPa. The band's hoop tension and the screw's pull run round the band, so the band prints with the bar's axis vertical (square to the bed), its ring lying in the layers (aicad's `designing-for-fdm` orientation rule: a clamp's bend in the bed's plane). A light band at right angles to the bar band cannot also lie in the layers in the same print; it is a separate piece printed its own way, or a cradle that carries little hoop load (a strap or a lightly loaded band).

## Rules of thumb

- **Shock:** a road bike on cobbles at 20km/h reaches peaks of 12.64 ± 1.90g at the front dropout (Viellehner and Potthast, ISBS 2023, citing their cobblestone study); an enduro mountain bike's handlebar saw a frequency-weighted peak of 144m/s², about 15g (Kirkwood et al. 2019). Design the light's holding for about 20g (`typical`, the larger of the two rounded up): a 100g light, about 20N.
- **The twisting moment on the band:** horizontal shocks are up to 0.9 of the vertical at the front dropout (Viellehner and Potthast); 20N on the light about 35mm above the bar's axis (bar radius 15.9mm, a band about 4mm, half the light 12.5mm, `typical`) is about 0.7Nm about the bar.
- **Screw preload:** T = K F d with K about 0.2 for dry steel screws (Mechcodex), so an M4 at 1Nm gives about 1250N, at 0.5Nm about 625N (`typical` arithmetic).
- **The band's grip on the bar:** a thin band at tension F presses on the bar with a total normal force of about 2πF, so its friction torque is about μ · 2πF · r (`typical`, the band-brake idealisation); with rubber μ about 0.5 (`typical`), F = 300N and r = 15.9mm, about 15Nm: twenty times the 0.7Nm shock moment. The grip is ample at hand-tight: the band's strength and its creep, not friction, limit the torque.
- **Tightening torque in PETG:** about 1Nm for an M4 into a nut pocket or insert (CNC Kitchen: an M3 nut pocket crushed at 2Nm, an insert turned at 3Nm), far under the 5Nm a carbon bar allows (Renthal).
- **Hoop stress:** 1250N across a band section 4mm thick × 15mm wide (60mm²) is about 21MPa: under PETG's 47MPa along the layers, but above its 18MPa interlayer adhesion (Prusament). So the band's hoop lies in the layers, and its section is at least about 4 × 15mm for an M4 at 1Nm (`typical` arithmetic).
- **Walls:** 2mm or more of plastic round a screw or a nut pocket, or where a clamp's load goes through (aicad's `designing-for-fdm` numbers, `typical`).
- **Fits on the bar:** the band's width along the bar about 15 to 25mm, so it fits beside a 40 to 65mm stem on a 90 to 120mm oversize section (`typical`, from Typical sizes).
- **The light's hold:** a cradle or band gripping about 1.5 diameters or more of the light's length (about 40mm of the 90mm), leaving about 15mm at each end clear for the lens and the switch (`typical`: the light's ends are not described).
- **Aim:** about 5 to 6° down for a lamp 0.9 to 1.1m up (StVZO §67(3), worked).

## Common beginner mistakes

- A closed ring that only fits over the bar's end, or a C-clip that must spring open by the bar's full width and cracks.
- The bore drawn at exactly 31.8mm with the halves meeting face to face: the screw bottoms the halves before the band grips, and the light spins round the bar at the first pothole.
- No liner: hard PETG on an aluminium or carbon bar slips and scratches; a sharp bore edge notches a carbon bar (Renthal).
- A plain nut, or thread-locker on a printed part (Loctite on thermoplastics), so the nut walks off or the plastic cracks.
- The band printed with the bar's axis lying on the bed, so the clamping hoop crosses the layers and the band splits along a layer at the screw ears.
- Thin ears and walls round the screw that crack or creep when the screw is tightened, and no washer under the screw head.
- A light cradle sized to exactly 25mm with no closing gap or liner, so the "about 25mm" light is either loose and rattles or will not go in.
- The light's axis not square to the bar, or no way to tilt it, so the beam points sideways or dazzles oncoming traffic (StVZO §67).
- A band too wide for the 31.8 section beside the stem, reaching the bar's taper.
- A mount in PLA, which creeps and softens in summer sun (`typical`).

## Checklist

1. [ ] Two printed halves (or a hinged band with a steel pin) that fit round the 31.8mm bar from the side, each piece its own part in PETG, about 15 to 25mm wide along the bar, beside the stem.
2. [ ] The bore sized from the bar: 31.8mm plus twice a stated liner, with a gap of about 1 to 3mm left between the clamping faces when tight on a 31.7 to 31.9mm bar.
3. [ ] A rubber liner (0.6 to 2mm, an inner-tube strip or shim) named, every bore edge rounded or chamfered, and no screw, nut or seam touching the bar.
4. [ ] M4 (or M5) screws through clearance holes with washers, into nylon-insert lock nuts in hex pockets or heat-set inserts; 2mm or more of wall round each; no thread-locker on the plastic.
5. [ ] The shock load stated (the light's mass, about 15 to 20g, sourced) and the band's grip and the tightening torque (about 1Nm for M4) worked out against it.
6. [ ] The light held in a cradle or band sized from 25mm plus its liner, with a closing gap, over about 1.5 diameters or more of its length, its ends clear, unable to slide or turn.
7. [ ] The light's axis square to the bar, pointing forward, tilted about 5 to 6° down (StVZO §67) by turning the band on the bar or by a locking pivot.
8. [ ] The bar band printed with the bar's axis square to the bed, its hoop in the layers; the light's holder printed so its own load runs along its layers.
9. [ ] The band's section at least about 4 × 15mm for an M4 at 1Nm, the hoop stress worked out against PETG's strength along and across layers.

## How people ask

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "the normal bar next to the stem", "oversize bar" | 31.8mm at the clamp area | a 31.8 bore plus liner, the band narrow enough for the section beside the stem (Sheldon Brown; Thomson) |
| "the strap broke", "a clamp instead of the strap" | a hard mount | a screwed band with a liner (Exposure, Lezyne, B&M) |
| "stay put on bumpy roads" | shock and vibration | a liner for grip, a lock nut, a sourced g-load (Viellehner and Potthast; Kirkwood; ISO 7040) |
| "not scratch the bar" | protect the finish (or a carbon bar) | rubber liner, rounded bore edges, no hardware on the bar (Renthal) |
| "a round tube about 25mm" | a torch-style light | a cradle or band from 25mm plus liner, with a gap to close (the commercial and printed mounts) |
| "point it at the road", "not blind drivers" | aim | about 5 to 6° down (StVZO §67) |

## Sources

- Sheldon Brown, "Bicycle Handlebar and Stem Dimension Crib Sheet" (31.8mm "road oversized", its control area 23.8mm; 25.4 and 26.0 clamps): https://sheldonbrown.com/cribsheet-handlebars.html
- BikeGremlin, "Bicycle handlebar dimension standards" (31.7 to 31.8 by how 1-1/4in is rounded): https://bike.bikegremlin.com/3784/bicycle-handlebar-dimension-standards/
- Park Tool, "Handlebar Removal & Installation: Flat Bars" (22.2, 25.4, 31.8 and 35mm; measure where the stem clamps; SAC-2 compound on carbon): https://www.parktool.com/en-us/blog/repair-help/handlebar-removal-installation-flat-bars
- Lennard Zinn, Technical Q&A, Velo (handlebar diameters 31.7 to 31.9mm and rarely round; seen via search, the page redirected to a login): https://velo.outsideonline.com/road/road-racing/technical-q-pedal-overlap-wheelbuilding-aero-lids-and-crank-design/
- Thomson, "31.8mm MTB Aluminum Handlebar" (straight over 90mm at the centre; clamp area 50mm Trail, 65mm Downhill): https://bikethomson.com/product/mtb-aluminum/
- Ti Cycles, "Handlebar Shim: 22.2mm - 31.8mm" (45 to 68mm wide; the wide one for bars with 60mm or more of clamp area): https://www.ticycles.com/components/handlebar-shim-222-318mm
- Renthal, "Handlebar Fitting" (no more than 5Nm for the stem and controls on carbon bars, 3Nm for hinged levers; all sharp edges removed where the clamp touches the bar): https://www.renthal.com/cycle/handlebar-fitting
- OneUp Components, "Carbon Handlebar & Stem Install" (stem faceplate 6Nm, lever clamp 5Nm; stem clamp width up to 65mm): https://can.oneupcomponents.com/pages/carbon-handlebar-stem-install
- Busch & Müller handlebar mount, via René Herse Cycles (aluminium, 40g, 25.4 to 31.8mm bars, oriented for standing or hanging lights): https://www.renehersecycles.com/shop/equipment/lights/busch-muller-handlebar-mount/
- Exposure Lights, handlebar bracket 31.8 to 35mm (a shim for 35 and 31.8mm bars and two rubber strips; seen via search): https://www.tweekscycles.com/exposure-lights-handlebar-bracket-31-8mm-35mm-useexpqrbk35/
- Lezyne, 31.8mm aluminium handlebar mount (composite cradle, molded rubber shims for grip and smaller bars, a thumbscrew with a 4mm hex; seen via search): https://ride.lezyne.com/products/1-led-hb31-v404
- Supernova universal handlebar mount (aluminium, hinged; seen via search): https://northwestbicycle.com/products/supernova-universal-handlebar-mount-31-8mm-clamp
- Printables, "Handlebar Flashlight Mount" by Jzooor (an M4 × 35mm hinge pin, M4 or M5 to clamp the bar, a strap round the torch; seen via search): https://www.printables.com/model/180509-handlebar-flashlight-mount
- Exposure Joystick dimensions and weight (30mm head, 112mm, 93 to 105g; seen via search): https://road.cc/content/review/exposure-joystick-mk17-306397
- SWHS lighting analysis, "Germany: Bicycle lighting in StVZO/TA" (§67(3): the beam's middle at 5m at half the lamp's height): https://swhs.home.xs4all.nl/fiets/tests/verlichting_analyse/verkeersregels/de_stvzo/index_en.html
- TOUR, "Adjusting your bike headlight correctly" (the 5m wall test; the cut-off just below the lamp's height; check it cannot be turned by hand): https://www.tour-magazin.de/en/buying-advice/electronics/lamps/adjusting-your-cordless-headlamp-correctly-maximum-beam-range-without-glare/
- Viellehner J. and Potthast W., "Gravel bike vibrations", ISBS Proceedings 41(1), 2023 (front dropout 3.41 to 2.07g resultant on gravel at 25km/h; horizontal up to 0.9 of vertical; road bike on cobbles at 20km/h, peaks 12.64 ± 1.90g, via search): https://commons.nmu.edu/isbs/vol41/iss1/110/
- Kirkwood L. A. et al., "Elite mountain bike enduro competition: a study of rider hand-arm vibration exposure", J Sci Cycling 8(1), 18-25, 2019 (accelerometer on the handlebar; peak weighted total vibration 144.14m/s²): https://jsc-journal.com/index.php/JSC/article/download/426/532/2344
- Prusa Polymers, Prusament PETG technical data sheet v1.1 (printed tensile yield 47 ± 2MPa horizontal, 50 ± 1MPa vertical xz, ISO 527-1; interlayer adhesion 18 ± 4MPa; elongation at yield 5.1%; HDT 68°C, ISO 75; density 1.27): https://prusament.com/wp-content/uploads/2022/10/PETG_Prusament_TDS_2021_10_EN.pdf
- CNC Kitchen, "Helicoils vs Threaded Inserts vs Embedded Nuts" (M3 in PETG: insert 119kg, side-pocket nut 86kg, bottom-pocket nut 166kg pull-out; torque-out 1 to 3Nm; 1Nm on M3 gives over 1500N): https://www.cnckitchen.com/blog/helicoils-threaded-insets-and-embedded-nuts-in-3d-prints-strength-amp-strength-assessment
- Filamentspecs, "Creep Resistance in 3D Printed Parts" (clamp-force loss in seven days about 11.5% PETG, 3% PLA; washers, larger bosses): https://filamentspecs.com/creep-resistance-3d-printed-parts/
- ISO 4032 hex nuts, M4 7mm across flats, 3.2mm thick (Engineering Hardware's table): https://engineeringhardware.com/guide/size/m4-hex-nuts/
- ISO 7040 nylon-insert lock nuts, M5 8mm across flats, 6.3mm tall (fasteners.eu's table; M4 7mm and about 6mm via search, BelMetric): https://www.fasteners.eu/standards/ISO/7040/
- Loctite on plastics (242 "Not Recommended" on thermoplastics for stress cracking; seen via search): https://loctiteadhesive.com/does-loctite-work-on-plastic/
- Chief Delphi, "Warning about Loctite touching ABS or Polycarbonate" (photographs of cracked parts; seen via search): https://www.chiefdelphi.com/t/pic-warning-about-loctite-touching-abs-or-polycarbonate/134228
- Mechcodex, "Bolt Torque to Preload: Nut Factor K" (T = K F d; K about 0.2 dry, ±20 to 30% scatter): https://mechcodex.com/learn/machine-design/bolt-torque-preload
- Vittoria, standard butyl inner tube (0.9mm wall): https://vittoria.com/products/standard-butyl-inner-tube
