# Conventions: a printed NEMA 17 stepper bracket at the end of a 2020 extrusion, driving a GT2 belt

Date: 2026-10-06
Purpose: the m2e task `stepper_mount`'s research: how a careful maker mounts a NEMA 17 stepper on the end of a 2020 aluminium extrusion for a belt-driven camera slider (the motor face's pilot and screw square, the screws' lengths, the T-nuts and the end tap, the belt's pull and the bracket's stiffness against it, the belt's line along the rail, its tensioning, and the room the shaft and the pulley need), so the reference's must-haves rest on sources and not on memory. Never shown to an agent.

Method: two hybrid stepper datasheets read as PDFs (Handson Technology's 17HS4401S drawing; Jkong's JK42HS series general specification), Aspina's summary of NEMA ICS 16-2001's frame 17 mounting sizes; the 2020 profile from Ooznest's and Rat Rig's product specifications and, by search where the pages refused the fetch tool, Misumi's HFS5 catalogue page and OpenBuilds' drop-in tee nut; Gates' PowerGrip GT2 Drive Design Manual read as text (registration drives, rigid frames, alignment, flanging, centre-distance allowance, idlers), and Gates' installation tension for a 6mm GT2 belt as quoted with Gates' catalogue figure by the Benchtop Machine Shop; Adafruit's GT2 20-tooth pulley; Pololu's NEMA 17 L-bracket and its screws; Prusament PETG's technical data sheet (read as text), Prusa's PETG and perimeter articles and Hubs on print orientation; ISO 273 clearance holes (via Engineering Hardware); and two camera-slider build guides (DIY Machines, The DIY Life). Claims backed by only one source are marked **(single source)**; a number with no source is marked `typical`, with the reasoning.

---

## Conventional structure

- **Where the motor sits.** At the rail's end, the stepper drives a toothed pulley; a belt runs from it along the rail to an idler at the other end and back, and the carriage is clamped to one span (DIY Machines, The DIY Life). The pulley turns in the plane the belt runs in, so for a belt running along the rail **the pulley's axis, and the motor's shaft, lie across the rail**: horizontal across it, or upright (The DIY Life: the motor's shaft "facing towards the extrusion", the pulley's teeth "lined up with the centre of the top slot"; DIY Machines: the shaft perpendicular to the rail). A shaft parallel to the rail would turn the pulley in a plane across the rail, and its belt could not run along it (Gates: the belt runs in the sprockets' plane; misalignment is limited to 1/4°, below).
- **The bracket's two faces.** A plate the motor's face screws to (the motor behind it, its shaft through it, the pulley on the far side), and a foot that fixes to the extrusion: against its end face with a screw into the end's tapped centre hole, or along a side face with M5 screws into T-nuts in its slot, or both (DIY Machines: M5 into the extrusion's tapped end; The DIY Life: "M5 button head screws and t-slot nuts"; metal NEMA 17 brackets for 2020 ship with M5 × 8 screws and M5 T-nuts, via search). Webs or gussets join the two where the belt's pull bends them.
- **The motor face** (NEMA ICS 16, frame 17, via Aspina; the motor's drawing): a 42mm square face (42.0mm max on the 17HS4401S drawing; NEMA's 1.7in), a pilot (register) boss 22.0mm across (0 / −0.05) and 2.0mm proud, four M3 tapped holes on a 31.0 ± 0.1mm square, 4.5mm deep at least, and a 5mm shaft 23 ± 0.5mm long (Handson 17HS4401S). The pilot centres the motor in its hole; the four screws clamp the face flat on the plate.
- **The 2020 profile:** 20 × 20mm, four slots about 6mm wide (6.0mm Rat Rig, 6.13mm Ooznest) and 6.0 to 6.1mm deep, a 4.2mm centre hole that is the M5 tap drill (Ooznest: tapped M5 × 0.8, 10mm deep; Misumi's HFS5-2020 end tapping M5, 15 deep, via search), in 6063-T5 or 6060-T5 aluminium; M5 is its screw (Ooznest; Rat Rig; OpenBuilds' M5 drop-in tee nut, 6 × 10 × 4.4mm, via search).
- **The belt and pulley:** a 6mm GT2 belt on a 20-tooth GT2 pulley with a 5mm bore: 16mm across its flanges, 16mm long, 12.2mm across its teeth, two set screws (Adafruit); its pitch diameter is 20 × 2mm / π = 12.73mm (`typical` arithmetic), so its two spans leave it 12.7mm apart.

## Typical sizes

| What | Size | Source |
|---|---|---|
| Motor face | 42.0mm square max; 1.7in (NEMA) | Handson 17HS4401S; Aspina (NEMA ICS 16-2001) |
| Pilot boss | Ø22.0mm (0 / −0.05), 2.0mm proud; NEMA 0.8661in, 0.03 to 0.09in deep | Handson; Aspina (NEMA ICS 16-2001) |
| Motor screws | 4 × M3 on a 31.0 ± 0.1mm square, tapped 4.5mm deep at least (NEMA's own holes are 0.150 ± 0.010in clearance for #4-40) | Handson; Aspina |
| Shaft | Ø5mm (0 / −0.012), 23 ± 0.5mm from the face | Handson |
| Motor mass, length | 280g, 40mm (17HS4401S); 0.22 to 0.5kg, 34 to 60mm (JK42HS series) | Handson; Jkong |
| Motor shaft limits | radial 28N at 20mm from the flange; axial 10N | Jkong JK42HS **(single source)** |
| Motor temperature | rise 80°C max; ambient −20 to +50°C | Handson; Jkong |
| M3 clearance holes | 3.2 / 3.4 / 3.6mm (fine / medium / coarse) | ISO 273 (Engineering Hardware) |
| M5 clearance holes | 5.3 / 5.5 / 5.8mm | ISO 273 (Engineering Hardware) |
| Screws a 3mm metal bracket uses | M3 × 6 into the motor; M5 × 8 into T-nuts | Pololu, ServoCity; metal 2020 brackets via search |
| 2020 slot | 6.0 to 6.13mm wide, 6.0 to 6.1mm deep | Rat Rig; Ooznest |
| 2020 centre hole | Ø4.2mm, tapped M5 × 0.8, 10mm deep (Ooznest) or 15mm (Misumi) | Ooznest; Misumi (via search) |
| 2020 stiffness, mass | I = 0.703 × 10⁴ mm⁴ (Ooznest), 0.742 × 10⁴ mm⁴ and 0.50kg/m (Misumi) | Ooznest; Misumi (via search) |
| M5 drop-in tee nut | 6 × 10 × 4.4mm | OpenBuilds (via search) |
| GT2 20T pulley, 5mm bore | 16mm across the flanges, 16mm long, 12.2mm across the teeth, 2 set screws | Adafruit |
| GT2 belt tension, 6mm, registration drive | 6 to 8 lbf (27 to 36N) a span: Gates' base 4 lbf (18N) × 1.5 to 2 | Benchtop Machine Shop, quoting Gates' catalogue |
| Belt alignment | no more than 1/4°, or 1/16in per foot (about 5mm per metre) | Gates GT2 Drive Design Manual, §10 |
| Tensioning allowance | 0.8mm of centre distance for a 500 to 1780mm belt, plus 1.8 to 2.8mm to install it over unflanged pulleys | Gates, Table 4 |
| PETG | HDT 68°C; tensile yield 47 MPa (horizontal), 50 MPa (vertical xz); modulus 1.5 to 1.6 GPa; interlayer adhesion 18 ± 4 MPa | Prusament PETG TDS |
| Print settings for a slider's printed parts | at least 4 walls, 20% infill or more, PETG | DIY Machines |

## Choices and decision rules

- **The shaft's direction.** Across the rail, so the belt runs along it (Conventional structure). Either across horizontally (the motor beside the rail's end, the pulley over the rail's centre line) or upright (the motor below or above the rail's end): both are conventional (The DIY Life; DIY Machines).
- **The belt's line.** One span runs parallel to the rail to the carriage's clamp, at the height (or offset) the carriage and the idler set, and both spans clear the extrusion and the bracket; the pulley and the idler are in one plane within 1/4° (Gates §10: misalignment "should not exceed 1/4° or 1/16" per foot"; it wears the belt unevenly and makes it track against a flange). A slider's span is far more than 8 × the pulley's diameter (12.7mm × 8 = 102mm), so Gates' rule is both pulleys flanged on both sides (Gates, flanged sprockets, rule 2); the GT2 printer pulleys are flanged (Adafruit).
- **How hard the belt pulls.** Gates' installation tension for a 6mm GT2 belt in a registration drive (a printer's, a slider's) is 6 to 8 lbf a span, 27 to 36N (Benchtop Machine Shop, quoting Gates). Both spans leave the pulley towards the far end, so the pulley, the shaft and the bracket carry their sum: about 55 to 70N (`typical` arithmetic), along the rail, towards its far end. Design for about 75N at the belt line (`typical`: the upper tension and a little over).
- **The motor's bearings set how far out the pulley goes.** The motor takes 28N radially at 20mm from its flange (Jkong) **(single source)**, less than the belts' 55 to 70N, so the pulley sits as close to the face as its hub and the bracket allow, its belt line well inside 20mm from the face, and the belt is not tensioned beyond what drives the carriage (DIY Machines: just enough that a step or two by hand shows at once at the carriage) (`typical` reasoning).
- **Rigid, not a spring.** Gates: for registration drives "Design frame/shafting to be rigid under load"; synchronous belts are "sensitive to fluctuations in center distance that can be caused by inadequate bracketry", and the centre distance "may collapse if the structure is not sufficiently rigid". A bracket that bends lets the belt slacken as the carriage accelerates: the user's "shouldn't flex".
- **Stiffness by arrangement first, then ribs.** A plate pulled in its own plane is stiff; a plate bent across its thickness is not: 75N on a 25mm cantilever 42mm wide and 5mm thick bends it about 0.6mm across its thickness, and 0.008mm in its plane, with E = 1.5 GPa (`typical` arithmetic, δ = F L³ / 3 E I; Prusament's modulus). So the bracket is arranged so the belt's pull runs in the plane of the plate and webs that carry it, or webs (gussets, ribs) are added in that plane between the motor plate and the foot on the extrusion; ribs stiffen far more for their material than a thicker wall (Hubs, `typical` in its numbers).
- **Print orientation.** FDM parts are 4 to 5 times stronger in the layers' plane than across them (Hubs); Prusament PETG's interlayer adhesion is 18 MPa against a 47 MPa tensile yield (TDS). So the bracket prints with the plane in which the belt bends it lying on the bed: the L's profile (the plate, the foot and the gussets in one plane) flat on the bed, not standing up. A hole whose axis then lies flat in the print (the 22mm pilot, the screw holes) gets a pointed (teardrop) top, since a round top that wide sags (`typical`). Strength comes mostly from perimeters, not infill (Prusa): 4 walls or more, 20% infill or more (DIY Machines); a solid region round each screw (`typical`).
- **Heat.** A stepper's case can rise 80°C above ambient at its rated current (Handson; Jkong), and PETG's heat deflection temperature is 68°C (Prusament TDS; Prusa: PETG for use below 80°C). PETG is the conventional material for printed motor mounts (Prusa: its printers' parts are PETG; DIY Machines), with the motor run below its rated current, which a slider's light load allows; PLA (about 55 to 60°C, `typical`) is not. The bracket touches the motor's face, not the body's sides (`typical`).
- **Fixing to the 2020.** M5 everywhere (Ooznest; Rat Rig; OpenBuilds). Two ways, often together:
  - **into the end tap:** an M5 screw through the bracket's end plate into the 4.2mm centre hole, tapped M5 (Ooznest: 10mm deep; Misumi: 15mm). The belt pulls the motor towards the far end, which presses the bracket onto the extrusion's end face (`typical` reasoning), so the end face takes the load in bearing; one centre screw alone lets the bracket turn, so a second screw, a T-nut in a side slot, or a key in a slot stops it;
  - **into T-nuts:** M5 screws through a foot on a side face into drop-in or slide-in T-nuts, at least two, along the slot. The screw reaches through the nut but not to the slot's floor: its length is the foot's thickness plus about 5mm, less than the slot's 6mm depth (`typical`, from the 4.4mm nut and the 6.0 to 6.1mm slot; metal brackets 3mm thick use M5 × 8).
  - A user's extrusion may not be tapped: the docstring says which it assumes (the 4.2mm hole is the M5 tap drill; Ooznest).
- **The motor's screws.** M3, with a clearance hole (3.2 to 3.6mm, ISO 273), long enough to engage about 3mm or more of the motor's thread and short of its 4.5mm depth (Handson): length = the plate's thickness under the head + 3 to 4.5mm. Pololu's 3mm bracket uses M3 × 6 (3mm engaged); a 5mm plate takes M3 × 8, a 6mm plate M3 × 10 (`typical` arithmetic). A screw that bottoms clamps nothing; Pololu warns other makers' motors may need other screws.
- **The plate's thickness at the motor** is a trade between stiffness and the shaft: the 23mm shaft (Handson) less the plate less a 1mm gap must hold the pulley's 16mm (Adafruit), so the plate at the shaft is about 6mm thick or less (`typical` arithmetic), or it is counterbored round the shaft on the pulley's side. Stiffness then comes from webs and the arrangement, not a thicker plate.
- **The pilot hole** clears the 22.0mm boss by a printed clearance (about 0.1 to 0.5mm, `typical`), through the plate (the shaft passes) or at least the boss's 2.0mm deep, so the face seats flat on the plate.
- **Tensioning.** Gates: "Provision should be made for center distance adjustment" (§10); a GT2 belt cut to length and clamped at the carriage is set only to its 2mm pitch, and each mm of centre distance takes up 2mm of belt (two spans), so the take-up is at least the 0.8mm Gates gives plus a tooth's 1mm, about 2mm, and a few millimetres more for stretch and installing: about 4mm or more (`typical` reasoning). Conventional ways: the motor's four holes and its pilot clearance slotted along the belt (Pololu's bracket slots its motor side for 2mm of play), the bracket's T-nut screws sliding along the rail with a screw to push it, or a screw-adjusted idler at the other end (The DIY Life's tensioning screw; DIY Machines' adjustable idler). Gates: spring-loaded idlers are "not recommended" on synchronous belts; the take-up is locked by screws.
- **The pulley's room.** The pulley's flanges (16mm across) clear the bracket and the extrusion all round by about 1mm or more (`typical`), its set screws can be reached with a key, and the belt can be looped on without taking the bracket off (Gates: "never force it over the flange").

## Rules of thumb

- Belt load: 27 to 36N a span (Gates via Benchtop); about 55 to 70N on the pulley, along the rail towards the far end (`typical` arithmetic); design for about 75N.
- Deflection at the belt line: well under Gates' 0.8mm tensioning allowance: under 0.2mm (`typical`, a quarter of it).
- Cantilever check: δ = F L³ / (3 E I), I = b t³ / 12, E = 1.5 GPa for PETG printed horizontally (Prusament); bending stress σ = 6 M / (b t²), against 47 MPa along the layers and 18 MPa across them (Prusament): 75N at 25mm on a 42 × 5mm section is about 11 MPa, a margin of 4 along the layers and under 2 across them (`typical` arithmetic).
- Motor screws: M3, length = plate under the head + 3 to 4.5mm (Handson's 4.5mm thread depth; Pololu's M3 × 6 through 3mm).
- T-nut screws: M5, length = the foot's thickness + about 5mm, under the slot's 6mm depth (Ooznest; Rat Rig; OpenBuilds' 4.4mm nut).
- End-tap screw: M5 engaging about 8mm or more (about 1.5 diameters in aluminium, `typical`), short of the tap's 10mm (Ooznest) or 15mm (Misumi) depth.
- Plate at the shaft: about 6mm or less, so the 23mm shaft holds a 16mm pulley with a 1mm gap (Handson; Adafruit).
- Pulley's belt line within about 15mm of the motor's face, inside the 28N-at-20mm rating's distance (Jkong) (`typical`).
- Alignment: 1/4° (Gates); about 0.9mm out of line over a 200mm belt span is the limit (`typical` arithmetic).
- Take-up: about 4mm or more (`typical` reasoning, above).
- Walls: 4 or more perimeters, 20% or more infill (DIY Machines; Prusa); plate and webs about 4 to 6mm (`typical`).

## Common beginner mistakes

- The shaft parallel to the rail: the pulley then turns across the rail and cannot drive a belt along it.
- A flat plate held on one edge, the belt bending it across its thickness: it springs and the belt slackens when the carriage starts (Gates: rigid bracketry; the arithmetic above).
- Printing the L standing up, so the belt's bending pulls the layers apart at the corner (Hubs; Prusament's 18 MPa interlayer adhesion).
- The pilot hole sized to the boss exactly, or left out, so the motor does not seat or is not centred (Handson's 22.0mm boss).
- Motor screws too long: they bottom in the 4.5mm threads and the motor is loose (Handson; Pololu's warning); or too short, catching a thread or two.
- T-nut screws too long, bottoming on the slot's floor before they clamp (Ooznest's and Rat Rig's 6mm slot depth).
- One screw into the end tap and nothing else: the bracket turns about it.
- The pulley pushed out to the end of the shaft, far from the face, loading the motor's bearings beyond their 28N at 20mm (Jkong).
- A plate so thick the pulley's hub, and its set screws, hang off the end of the shaft (Handson's 23mm shaft; Adafruit's 16mm pulley).
- The belt rubbing the extrusion, the bracket or a screw head, or running out of line with the idler (Gates §10).
- No way to tension the belt, or a spring tensioner (Gates: provision for adjustment; spring idlers not recommended).
- PLA, which softens on a warm motor (Prusament's PETG HDT; Handson's 80°C rise).
- Square inside corners where the plate meets the foot, where the bending is greatest (`typical`).

## Checklist

1. An assembly: the printed bracket (PETG), the NEMA 17 motor and a length of 2020 extrusion as context parts, placed where they mate, not overlapping.
2. The motor's shaft across the rail and the belt along it: one span parallel to the rail within 1/4°, at the carriage's height, clear of the extrusion and the bracket.
3. The NEMA 17 face from its standard: a pilot hole clearing the 22.0mm boss, four M3 clearance holes on the 31.0mm square centred on it, the face seated flat on the plate.
4. Four M3 screws named, each engaging 3 to 4.5mm of the motor's thread.
5. Fixed to the 2020 with M5s: into its tapped end, or into at least two T-nuts in a slot, screws short of the slot's floor; kept from turning; the end's tapping stated as given or assumed.
6. The shaft long enough for the pulley (the plate at the shaft about 6mm or less), the pulley's flanges clear of the bracket and the rail, its belt line close to the motor's face, its set screws reachable.
7. The belt's pull stated (about 55 to 70N on the pulley, along the rail), carried by the bracket in the plane of its plates or by webs in that plane, with its deflection at the belt line worked out (under about 0.2mm).
8. Printed with the belt's bending in the layers' plane; flat-lying holes pointed; 4 or more perimeters; inside corners on the load path filleted.
9. A take-up of about 4mm or more, held by screws: slotted motor holes, a sliding foot, or a named idler-end tensioner.
10. PETG, the motor run below its rated current, the bracket on the motor's face only.

## How people ask

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "a GT2 pulley on the motor can drive a belt running along the rail" | a belt drive along the rail | the shaft across the rail, the pulley's plane along it (The DIY Life; DIY Machines; Gates §10) |
| "at the end of a 2020 extrusion" | an end bracket | M5 into the end tap and/or T-nuts in a slot (Ooznest; DIY Machines; The DIY Life) |
| "it shouldn't flex when the belt is tight" | stiffness against the belt's pull | the pull in the plates' plane, webs, layers along the bend (Gates; Hubs; Prusament) |
| "NEMA 17" | the frame-17 face | the 22mm pilot, the 31mm M3 square (NEMA ICS 16 via Aspina; Handson) |
| "a little camera slider" | light load, smooth motion | a modest belt tension, a rigid registration drive (Gates; DIY Machines) |

## Sources

- Handson Technology, "17HS4401S 1.7A Torque: 43N.cm Stepper Motor" data specs (42.0mm max face, Ø22.0 (0 / −0.05) pilot 2.0mm proud, 4 × M3 on 31.0 ± 0.1mm, depth 4.5mm min, Ø5 shaft 23 ± 0.5mm, temperature rise 80°C max, 280g): https://www.handsontec.com/dataspecs/17HS4401S.pdf
- Jkong Motor, "1.8° 42mm Hybrid Stepper Motor, NEMA17, JK42HS series" general specification (max radial force 28N at 20mm from the flange, max axial force 10N, temperature rise 80°C max, ambient −20 to +50°C, masses 0.22 to 0.5kg): https://www.electronicoscaldas.com/datasheet/JK42HSxx-Series_Jkong-Motor.pdf
- Aspina, "NEMA17 stepper motor selection guide: mounting dimensions" (NEMA ICS 16-2001: 1.7in flange, pilot 0.8661in, 0.03 to 0.09in deep, holes 0.150 ± 0.010in): https://eu.aspina-group.com/en/learning-zone/columns/what-is/034/
- Ooznest, "Cut To Size 20x20mm T/V-Slot Aluminium Extrusion" (slot 6.13mm wide, 6.1mm deep, end hole 4.2mm, M5 × 0.8 tapped 10mm deep, 6063-T5, I 0.703 × 10⁻⁸ m⁴, BS EN 755): https://ooznest.co.uk/product/20x20mm-t-v-slot-aluminium-extrusion-profile-silver-cut-to-size/
- Rat Rig, "V-Slot 2020" (slot 6mm wide, 6mm deep, 6060-T5): https://ratrig.com/products/v-slot-2020-standard
- Misumi, HFS5 series aluminium extrusions, 20mm square (HFS5-2020: Ø4.2 centre hole, end tapping M5 depth 15, 0.50kg/m, I 0.742 × 10⁴ mm⁴; seen via search, the page refused the fetch tool): https://us.misumi-ec.com/pdf/fa/2010/p2239.pdf
- OpenBuilds, "Drop In Tee Nuts" (M5, 6 × 10 × 4.4mm, with low-profile M5 screws; seen via search, the site did not resolve for the fetch tool): https://us.openbuilds.com/drop-in-tee-nuts/
- Gates, PowerGrip GT2 Drive Design Manual (registration drives: "Design frame/shafting to be rigid under load", "Keep belts tight"; air-moving drives: belts "sensitive to fluctuations in center distance … caused by inadequate bracketry"; §10 Drive Alignment: misalignment "should not exceed 1/4° or 1/16" per foot", provision for centre-distance adjustment; flanging rules; Table 4 centre-distance allowances; spring-loaded idlers not recommended): https://docs.rs-online.com/5016/0900766b8002d3b7.pdf
- Benchtop Machine Shop, "Printer: Belt Tension" (Gates' 6 to 8 lbf for a 6mm GT2 belt in a registration drive, the base 4 lbf × 1.5 to 2, with Gates' catalogue figure): http://benchtopmachineshop.blogspot.com/2019/04/printer-belt-tension.html
- Adafruit, "Aluminum GT2 Timing Pulley, 6mm Belt, 20 Tooth, 5mm Bore" (16mm across, 16mm long, 12.2mm across the teeth, two set screws): https://www.adafruit.com/product/1251
- Pololu, "Stamped Aluminum L-Bracket for NEMA 17 Stepper Motors" (3mm aluminium, M3 × 6 screws, slots with 2mm of play, other makers' motors may need other screws): https://www.pololu.com/product/2266
- ServoCity, "NEMA 17 Stepper Motor Mount" (M3 × 6 screws to the motor): https://www.servocity.com/nema-17-stepper-motor-mount/
- Engineering Hardware, "Clearance Hole Sizes (ISO 273)" (M3 3.2 / 3.4 / 3.6mm, M5 5.3 / 5.5 / 5.8mm, fine / medium / coarse): https://engineeringhardware.com/fastener/clearance-hole-sizes/
- Prusa Polymers, Prusament PETG technical data sheet (HDT 68°C, ISO 75; tensile yield 47 / 50 MPa, modulus 1.5 / 1.6 GPa, ISO 527-1; interlayer adhesion 18 ± 4 MPa): https://prusament.com/wp-content/uploads/2022/10/PETG_Prusament_TDS_2021_10_EN.pdf
- Prusa Knowledge Base, "PETG" (for use below 80°C; the printers' own parts are PETG): https://help.prusa3d.com/article/petg_2059
- Prusa Knowledge Base, "Layers and perimeters" ("The strength of a model is mostly defined by the number of perimeters"): https://help.prusa3d.com/article/layers-and-perimeters_1748
- Hubs, "How does part orientation affect a 3D print?" (XY 4 to 5 times stronger than Z; layers parallel to the load): https://www.hubs.com/knowledge-base/how-does-part-orientation-affect-3d-print/
- DIY Machines, "DIY 3D Printable Motorised Camera Slider" (2040 extrusion tapped M5 at both ends, an M5 × 20 into the end, M3 × 8 into the motor, the shaft across the rail, an adjustable idler, at least 4 walls and 20% infill, PETG): https://www.diymachines.co.uk/diy-3d-printable-motorised-camera-slider
- The DIY Life, "DIY Motorised Camera Slider With Object Tracking" (2040 extrusion, M5 button heads and T-nuts, the shaft facing the extrusion, the pulley's teeth in line with the slot, a tensioning screw): https://the-diy-life.com/diy-motorised-camera-slider-with-object-tracking/
