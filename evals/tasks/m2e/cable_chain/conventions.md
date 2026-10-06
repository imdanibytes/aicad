# Conventions: a printed snap-together cable chain for a 3D printer's moving bed

Date: 2026-10-06
Purpose: the m2e task `cable_chain`'s research: how a cable chain (a drag chain, an energy chain, a cable carrier) is sized and built, from the cable makers' and chain makers' design rules and from well-regarded printed chains, so that the reference's must-haves for a printed PETG chain carrying a 15 × 8mm cable bundle to a bed-slinger's bed round a curve about 80mm across rest on sources and not on memory. Never shown to an agent.

Method: the chain makers' design guides read as web pages or PDF text (igus's filling rules, its blog on cable diameter, its E2 micro series 04 datasheet and its E2/000 page; Tsubaki KabelSchlepp's Technical Handbook; Machine Design's "Sizing and selecting cable carriers"); Lapp's technical tables T0 on bending radius; the Bayer (Covestro) snap-fit design guide and Protolabs Network's (Hubs) snap-fit guide for 3D printing; the Prusament PETG technical data sheet; the source of NopSCADlib's parametric printed drag chain (nophead) and the ERCF printed drag chain's README; the Ender-3's and Prusa MK4's build volumes, via search listings. Printables, Thingiverse and Cults pages of printed chains refused the fetch tool and are not cited. Claims backed by only one source are marked **(single source)**; a number with no source is marked `typical`.

---

## Conventional structure

- **A chain of identical links, each pivoting on the next,** with a fixed end bracket and a moving end bracket (igus series 04: "Mounting Bracket", fixed end and moving end; KabelSchlepp: fixed end FE and moving end ME). The chain lies in a U: a lower run on the fixed side, a 180° bend, an upper run to the moving end, and it rolls as the machine moves (KabelSchlepp Step 6; igus series 04 installation drawing).
- **Each link is a box section round the cables:** two side plates (cheeks), a floor and a roof (crossbars) (NopSCADlib: side wall 1.6mm, floor and roof 1.5mm by default). Each link's one end has its cheeks inside (inner cheeks, carrying pins) and the other its cheeks outside (outer cheeks, with holes), so the next link's inner cheeks fit between this link's outer cheeks and its pins snap into their holes (NopSCADlib's "Outer cheeks", "Inner cheeks" and "Pin").
- **The pivot is a pin-and-socket snap:** the outer cheeks spring apart over the pins and close round them; a conical (chamfered) pin is the lead-in (NopSCADlib: a conical pin for the version printed without supports, its height the wall plus the clearance; the pin's radius a quarter of the link's outer height). Its axis is across the chain, at the link's mid-height (NopSCADlib: the hole at `r = os.z / 2`), so the cables in the middle of the section keep their length as the chain bends (`typical`).
- **Stops at every joint:** each link turns only so far one way (the bend), and not past straight the other way (NopSCADlib: "Each link has a maximum bend angle of 45°, so the minimum radius is proportional to the link length"; a cam on the inner cheek and a cut-out in the roof stop it straight and at full bend). Unsupported chains over short travels are made with a slight positive camber, so the upper run holds itself up (igus series 04: "Unsupported Energy Chains feature positive camber over short travels").
- **End brackets** fix the first and last links to the machine, by screws (NopSCADlib: screw lugs, four screw positions at each end; igus series 04: polymer one-piece mounting brackets for fixed and moving ends), and the cables are clamped off both ends so they cannot walk in or out (KabelSchlepp, installation step 6; igus: strain relief).
- **Inside, smooth and round:** chain makers sell their chains on "smooth, cable-friendly inner contour and rounded crossbars" (igus E2/000), and a carrier that is "not cable friendly" is one of KabelSchlepp's named causes of cable failure.
- **Printed chains are PETG or ABS, not PLA:** PLA creeps and the chains fall apart (ERCF drag chain README: "PLA not recommended because it tends to creep over time"); the link prints upright, its pins' axes along the bed (NopSCADlib's `horihole` and `teardrop` pin holes, a version with and one without supports).

## Typical sizes

| What | Values | Source |
|---|---|---|
| Inner height for a cable of diameter d | at least d + 10% (electrical round cables); at least 1mm clear all round | igus filling rule, igus blog; KabelSchlepp Step 1 |
| Inner width | the sum of the cables' diameters each + 10% (each at least 1mm clear) | KabelSchlepp Step 1 2a; Machine Design |
| Cavity fill | at most 60% of the cavity's area | KabelSchlepp Step 1 2b, and tip 5; Machine Design |
| A small commercial chain | E2 micro series 04: inner 7 × 7mm (widths 7 to 30mm), outer height 10mm, pitch 16.7mm, R 15, 18, 28, 38 and 48mm, H 40, 46, 66, 86 and 106mm | igus series 04 datasheet |
| Loop's outside height | H = 2R + the link's outer height (series 04: R 15mm, H 40mm, link 10mm high) | igus series 04 (worked); NopSCADlib `drag_chain_z` = 2R + outer height |
| Required clearance height | HF = H + 5mm (series 04, light fill); H × 1.10 for crown and pre-tension | igus series 04; KabelSchlepp Step 3 1b |
| Chain length, fixed point at the centre of travel | S/2 + K, K = πR + a safety buffer (series 04: K 85mm at R 15) | igus series 04 |
| Loop length (plastic carriers) | LB = πR + 2 × pitch; chain Lk = S/2 + LB (centre), S + LB (fixed end at an end of travel); links = Lk / pitch, rounded up | KabelSchlepp Steps 5 and 6 |
| Printed link walls | side walls 1.6mm, floor and roof 1.5mm; joint clearance 0.1mm | NopSCADlib `drag_chain()` defaults **(single source)** |
| Printed pin | radius a quarter of the link's outer height; pin height (the undercut) the wall + the clearance | NopSCADlib **(single source)** |
| Bend per link | at most 45° in NopSCADlib's chain, its pivot-centre radius = pitch / (2 sin 22.5°) = 1.31 × pitch | NopSCADlib `drag_chain_radius` |
| PETG | yield strain 5.1%, tensile modulus 1.5GPa, yield strength 47MPa in the layers' plane; interlayer adhesion 18MPa; heat deflection 68°C; bed 80 ± 10°C | Prusament PETG TDS (ISO 527-1, ISO 75) |
| Bed-slinger Y travel | Ender-3 220 × 220 × 250mm build volume; Prusa MK4 250 × 210 × 220mm (Y 210mm) | Newark's Ender-3 Pro listing; 3DPros MK4 page (via search) |

## Choices and decision rules

- **Inner size from the bundle.** Inner height: the largest cable's (here the bundle's) thickness + 10%, and at least 1mm clear all round (igus: "at least 10 % clearance space all round" for round electrical cables; max diameter = inner height − 10%; KabelSchlepp: add 10% to the outside diameter, "X" > 1.0mm). For the user's 8mm-thick bundle: 8 × 1.1 = 8.8mm, 8 + 2 × 1 = 10mm, so an inner height of at least 10mm. Inner width: 15 × 1.1 = 16.5mm, 15 + 2 = 17mm, so at least 17mm. Then the fill check: the cables' cross-section at most 60% of the cavity (KabelSchlepp); the bundle's 15 × 8 = 120mm² envelope, counted whole (conservative), wants 200mm² (for example 20 × 10mm); round cables fill about π/4 of their envelope (about 94mm², `typical` arithmetic), which a 17 × 10mm cavity (170mm², 55%) meets.
- **Not too roomy either:** KabelSchlepp wants dividers "when cable or hose outside diameters are less than 60% of the selected or available inner cavity total height", so cables cannot cross over and tangle. For an 8mm bundle that is an inner height of at most about 13mm (8 / 0.6), or the cables sleeved into one bundle or divided **(single source)**.
- **Bend radius against the cables.** The chain's radius must not be less than the cables' minimum radius for continuous flexing (KabelSchlepp Step 3: "always choose a cable carrier that has a minimum bend radius (KR) that is equal to or larger than the manufacturer's recommended minimum continuously-flexing bend radius"; Lapp T0: "The radius implemented with the power/drag chain must not be lower than the minimum bending radius"). Lacking a maker's figure, KabelSchlepp's rules of thumb are 7.5 × d for continuous hi-flex cables and 10 × d for standard continuous-flex cables. Lapp defines the minimum bending radius as "the inner radius relative to the surface of the curved cable", so the check is at the cables' inner surface, about R − (inner height) / 2 from the bend's centre when R is to the pivot line at the link's mid-height (`typical` geometry).
- **Reading "a curve about 80mm across".** Chain makers quote the bend two ways: R, to the chain's centre line, and H, the loop's outside height, 2R + the link's height (igus series 04). A non-maker's "across" is most likely the outside size of the U (H about 80mm, so R about 33mm with a 14mm-high link), or possibly the bend's diameter (2R about 80mm, R 40mm) (`typical` reading). The design states which, and checks the cables against the R it gets. At R 33mm and a 10mm inner height the cables' inner surface is at about 28mm: a 3mm cable passes 7.5 × d (22.5mm) but not 10 × d (30mm); a cable of more than about 3.7mm (7.5 × d) fails it, and an 8mm cable (taking the bundle's thickness as one cable) would need 60 to 80mm. So the design names the cables it assumes (a bed's heater pair and thermistor pair, about 2 to 3.5mm each, `typical`), and tells the user if the curve is tighter than their cables allow.
- **Pitch and stop angle make the radius.** A chord of the pitch p on a circle of radius R subtends θ = 2 asin(p / 2R) (NopSCADlib: R = (p / 2) / sin(θ / 2), θ 45°). So pitch and stop angle are chosen together: R 33mm with p 18mm gives θ about 32° and about 6 links in the 180°; p 25mm gives θ about 45° (NopSCADlib's limit) and only 4. A shorter pitch makes a rounder bend (more links in the 180°, less polygon effect: igus E6 sells itself on minimising it) at the cost of more joints (`typical`). Commercial chains of this size run R from about 0.9 to 2.9 × the pitch (igus series 04: p 16.7mm, R 15 to 48mm).
- **The stop the other way:** at straight, or a few degrees past it for camber (igus series 04's positive camber), so the upper run is self-supporting over a bed-slinger's short travel and does not sag into a reverse bend; KabelSchlepp names the reverse bend radius (RKR) as a property of the carrier.
- **The snap.** The pin's height is the undercut y the cheek must spring past. For a cantilever of constant rectangular section, y = 0.67 ε l² / h (Bayer Table 1, design 1), so the strain is ε = 1.5 y h / l²; a cheek tapering to half its thickness takes more than 60% more deflection (Bayer, design 2). Permissible strain: amorphous plastics, for a single brief snap, up to about 70% of the yield strain; for frequent separation and rejoining, about 60% of that (Bayer, Table 2). PETG is amorphous with a 5.1% yield strain (Prusament), so about 3.5% for links snapped once, about 2.1% for links that are taken apart and snapped again (`typical` arithmetic from those sources). A root fillet at least half the cantilever's thickness, a 1mm minimum thickness, the section tapered towards the tip (Hubs). Example: a 1.6mm cheek springing 1.7mm over 12mm: ε = 1.5 × 1.7 × 1.6 / 144 = 2.8% (`typical` arithmetic).
- **The pivot's running clearance:** NopSCADlib leaves 0.1mm round its joints (a tuned printer) and Hubs recommends 0.5mm nominal clearance for FDM snap-fits; so a pin-to-bore clearance of about 0.2 to 0.5mm on the diameter, and about 0.1 to 0.3mm between the cheeks (`typical`, from those two).
- **Print orientation.** "Avoid snap-fit cantilevers built vertically in the Z direction" (Hubs); PETG's interlayer adhesion (18MPa) is well under its in-plane yield strength (47MPa) (Prusament). So the link prints upright, floor or roof on the bed, its cheeks standing: each cheek then flexes outwards in the bed's plane, its bending stress along the layers, and the pins' axes lie along the bed, their bending also in the layers. A hole in a standing cheek is a horizontal hole, round only if small, otherwise teardropped (NopSCADlib's `teardrop` and `horihole`). The crossbar over the cables is a bridge if the link is closed and printed floor-down; NopSCADlib prints it roof-down with supports, or uses a support-free version with conical pins.
- **Material:** PETG (the user's choice) over PLA, which creeps (ERCF). The moving bracket fixes to the bed's carriage, not to the heated plate: PETG's heat deflection temperature is 68°C (Prusament), below the 80 ± 10°C a PETG print wants on the bed.
- **Strain relief:** clamp each cable off each end of the chain (KabelSchlepp); igus recommends 10 to 30 × the cable's diameter from the end of the bend to the fixed point for round cables, or relief at the bracket for its own chainflex cables (igus filling rule).
- **Travel and length.** Fixed point at the centre of travel is the shortest chain (KabelSchlepp formula 1; igus "center mount"). Assumed travel for a bed-slinger: about 250mm (the Ender-3's 220mm build depth on a 235mm bed, or the MK4's 210mm, plus homing and overrun; `typical`). With R 33mm and p 18mm: L = 125 + π × 33 + 2 × 18 = 265mm, 15 links (rounded up, KabelSchlepp Step 6 4).

## Rules of thumb

- Inner height ≥ bundle thickness × 1.1 and ≥ thickness + 2mm: 10mm for 8mm (igus; KabelSchlepp).
- Inner width ≥ bundle width × 1.1 and ≥ width + 2mm: 17mm for 15mm (KabelSchlepp).
- Fill ≤ 60% of the cavity (KabelSchlepp; Machine Design).
- Inner height ≤ about bundle / 0.6 (13mm for 8mm), or the cables sleeved or divided (KabelSchlepp).
- Cable's flexing radius: maker's figure; else 7.5 × d (hi-flex) or 10 × d (standard continuous-flex) (KabelSchlepp), checked at the cable's inner surface (Lapp).
- θ_max = 2 asin(p / 2R); loop outside height H = 2R + link height (NopSCADlib; igus).
- Bend per link ≤ 45° (NopSCADlib), so at least 4 links in the 180°; more makes a rounder roll (`typical`).
- Chain length = S/2 + πR + 2p for a centre-mounted fixed end; links rounded up (KabelSchlepp; igus).
- Snap strain ε = 1.5 y h / l² ≤ 3.5% for PETG snapped once, ≤ about 2% if reopened (Bayer; Prusament).
- Root fillet ≥ 0.5 × the flexing section's thickness; ≥ 1mm thick (Hubs).
- Pin-to-bore clearance 0.2 to 0.5mm on the diameter (NopSCADlib; Hubs; `typical` band).
- Space above the loop: H × 1.1 (KabelSchlepp) or H + 5mm (igus series 04).

## Common beginner mistakes

- A cavity sized to the bundle with no clearance, so the cables rub and are squeezed in the bend (igus; KabelSchlepp "packed too tight").
- A chain radius chosen for the space and never checked against the cables, or checked at the chain's centre line instead of the cable's inner surface (KabelSchlepp; Lapp).
- No stop the straight way, so the upper run sags into a reverse bend and the chain folds on itself (igus camber; KabelSchlepp's reverse bend radius).
- A pitch too long for the radius: the bend is a polygon of three or four links that jerks as it rolls (`typical`; NopSCADlib's 45° limit).
- Snap pins with no lead-in, or cheeks too short or thick for the pin's height, so the cheek cracks on assembly (Bayer strain; Hubs).
- Links printed with the snapping cheek's flex across the layers, so it splits along a layer (Hubs; Prusament interlayer 18MPa).
- A wide flat roof bridged unsupported, sagging into the cable space (`typical`).
- Sharp inside edges at the crossbars and the joints that chafe the cables over thousands of cycles (igus E2/000; KabelSchlepp).
- PLA links, which creep and come apart (ERCF).
- The moving bracket screwed to the heated plate, where PETG softens (Prusament HDT 68°C).
- Cables not clamped at the ends, so they walk out of the chain (KabelSchlepp).
- A chain one or two links short, so it pulls taut at the end of travel (KabelSchlepp: round up).

## Checklist

1. Identical PETG links with two end brackets; an assembly that shows the straight run and the whole 180° bend; the number of links for the travel stated.
2. Inner width at least 17mm and inner height at least 10mm (the bundle + 10%, and 1mm all round), fill at most 60%, the height no more than about 13mm unless the cables are sleeved or divided.
3. The "80mm across" read and stated (loop outside height 2R + link height, or 2R), the built bend measured to it.
4. The cables' minimum flexing radius (named cables, maker's figure or 7.5/10 × d) checked against the radius at their inner surface; the user told if it does not pass.
5. Pitch and stop angle consistent with R (θ = 2 asin(p / 2R)), a stop at full bend and a stop at straight (or slight camber), at least 4 and preferably 5 or more links in the 180°.
6. The snap: a pin and socket with a lead-in, the cheek's strain computed and at most 3.5% (PETG, once) or about 2% (reopened), a root fillet, a stated running clearance.
7. Printed upright without support: the snapping cheeks flex in the bed's plane, the pins along the bed, holes in standing walls round only if small or teardropped, the roof printable.
8. Smooth, rounded inner edges on the cable path, crossbars included.
9. End brackets: two or more screws each, clearance holes, the moving end on the bed's carriage (not the heated plate), the cables clamped at both ends.
10. Chain length = S/2 + πR + 2p (fixed point at the centre) or S + LB (at an end), the travel assumed and stated, the links rounded up.

## How people ask

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "cable chain", "drag chain", "energy chain", "cable carrier" | a chain of pivoting links | links, end brackets, stops (igus; KabelSchlepp) |
| "the snap-together kind", "I can snap the links together" | links that snap on pins | pin-and-socket, strain under the PETG limit (NopSCADlib; Bayer) |
| "bend round a curve about 80mm across" | the loop's size | R and H (2R + link height) (igus series 04) |
| "without pinching them" | room and radius for the cables | 10% clearance, 60% fill, R ≥ cable's minimum (igus; KabelSchlepp; Lapp) |
| "to my printer's moving bed" | a bed-slinger's Y axis | travel about 210 to 235mm, moving end on the carriage (Ender-3; MK4) |

## Sources

- igus, "General rules for cables and hoses in the energy chain" (10% clearance all round for round electrical cables, 20% for hydraulic hoses; d1 + d2 > 1.2 × inner height needs no separator; 10 to 30 × d from the bend's end to the fixed point): https://www.igus.eu/energy-chain/wiki/filling-rule
- igus blog, "How large can be the maximum cable diameter in the energy chain?" (electrical cables: inner height − 10%): https://blog.igus.eu/knowledge-base/how-large-can-be-the-maximum-cable-diameter-in-the-energy-chain/
- igus, Energy Chain System E2 Micro Series 04 datasheet (inner 7 × 7mm, outer height 10mm, pitch 16.7mm, R 15 to 48mm, H 40 to 106mm, K = π R + safety buffer, chain length S/2 + K, positive camber unsupported, mounting brackets): https://www.igus.com/us/pdf/s04.pdf
- igus, "System E2/000" (smooth, cable-friendly inner contour and rounded crossbars; seen via search): https://www.igus.com/cable-carriers/resources/energy-chains-system-e2-000-advantages-com
- Tsubaki KabelSchlepp, "Dynamic Cable & Hose Carrier Systems Technical Handbook", 3rd ed. (Step 1: +10% for cables, X > 1.0mm, dividers below 60% of hi, fill ≤ 60%; Step 3: KR ≥ the cables' flexing radius, 7.5 × d hi-flex, 10 × d standard, H × 1.10; Steps 5 and 6: LB = 3.14 × KR + 2t, Lk = Ls/2 + LB, links rounded up; failure causes; clamp cables off each end): https://www.ustsubaki.com/wp-content/uploads/kabelschlepp-02-technical_handbook.pdf
- Machine Design, "Sizing and selecting cable carriers" (ideal fill 60%; 10% for cables, 20% for hoses; curve length (R × π) + 2 pitches; carrier length travel/2 + offset + CL): https://machinedesign.com/archive/sizing-and-selecting-cable-carriers
- Lapp, Technical Tables T0, "Safe use of our products" (a drag chain's radius must not be lower than the cable's minimum bending radius, defined at the inner surface of the curved cable; cites DIN VDE 0298-3): https://contentmedia.lappcdn.com/e/lapp/ujrekEyFpg2cp9X-6tTrUg~~
- Bayer MaterialScience, "Snap-Fit Joints for Plastics: A Design Guide" (Table 1 cantilever equations, y = 0.67 ε l² / h; amorphous plastics to about 70% of the yield strain for a single snap; 60% for repeated joining; a tapered arm takes 60% more deflection): https://fab.cba.mit.edu/classes/S62.12/people/vernelle.noel/Plastic_Snap_fit_design.pdf
- Protolabs Network (Hubs), "How to design snap-fit joints for 3D printing" (0.5mm nominal FDM clearance; root fillet ≥ 0.5 × thickness; ≥ 1mm thick; taper; avoid cantilevers built in Z): https://www.hubs.com/knowledge-base/how-design-snap-fit-joints-3d-printing/
- Prusa Polymers, Prusament PETG technical data sheet v1.1 (ISO 527-1: yield strength 47MPa, modulus 1.5GPa, elongation at yield 5.1%; interlayer adhesion 18MPa; HDT 68°C, ISO 75; bed 80 ± 10°C): https://prusament.com/wp-content/uploads/2022/10/PETG_Prusament_TDS_2021_10_EN.pdf
- nophead (Chris Palmer), NopSCADlib `printed/drag_chain.scad` (45° per link, R = pitch / 2 / sin 22.5°, outside of the bend 2R + outer height, walls 1.6/1.5/1.5mm, clearance 0.1mm, pin radius outer height / 4, conical pins, teardrop holes, screw lugs at the ends, links = travel / pitch + 4): https://github.com/nophead/NopSCADlib/blob/master/printed/drag_chain.scad
- Tigra-Astronomy, ERCF drag chain README (ABS or PETG; PLA creeps and chains fall apart; pin-and-socket links): https://github.com/Tigra-Astronomy/ERCF-drag-chain
- Newark, Creality Ender-3 Pro listing (220 × 220 × 250mm build volume; seen via search): https://www.newark.com/creality-3d/ender-3-pro/3d-printer-220-x-220-x-250mm-1/dp/81AC2409
- 3DPros, "Prusa MK4 Specs and Information" (250 × 210 × 220mm; seen via search): https://3dpros.com/printers/prusa-mk4
