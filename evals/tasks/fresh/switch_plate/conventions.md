# Conventions: a printed cover plate for a US single toggle switch

Date: 2026-10-04
Purpose: the fresh task `switch_plate`'s research: how a US single-gang toggle wall plate is conventionally made (its outline, the toggle opening, the two screws and their countersinks, how it seats on the wall), with the published numbers, so the reference's must-haves rest on sources and not on memory. Never shown to an agent.

Method: the text of ANSI/NEMA WD 6-2016 (Wiring Devices, Dimensional Specifications; its wallplate pages 1 and 7, read from the archive.org copy's OCR text), NEC 404.9 as quoted by a code-training page and the IRC's E4001.11 on UpCodes, makers' and sellers' size pages (Kyle Switch Plates, wallplate.store, Archtoolbox), Leviton's 80701 nylon plate listing, the ASME B18.6.3 oval-head table, a tap-and-clearance drill chart, a plate seller's fitting advice, and sections 6 and 7 of `docs/superpowers/research/2026-10-01-construction-conventions.md` (cited as R §6, R §7). WD 6's figures are drawings whose letters the OCR lost; only the tabulated values and notes are used. Claims backed by only one source are marked **(single source)**. 1 in = 25.4mm.

---

## Conventional structure

- **A shallow tray, not a flat sheet.** A plate is a thin face with a skirt (return) round its edge that reaches back to the wall; the skirt's rim is what touches the wall, and the face stands off it by the plate's depth: 5/32in, 4.0mm (Kyle Switch Plates), 0.22in, 5.6mm overall for Leviton's nylon 80701 (Leviton listing). The front edge is bevelled or rounded.
- **Device mount:** a toggle plate is screwed to the switch's yoke (its metal strap), not to the box: two screws on the plate's vertical centre line, above and below the toggle, into the yoke's tapped holes (Kyle Switch Plates: toggle plates are "Device Mount"). The yoke's plaster ears rest on the wall, so the plate's bearing round each screw and its rim both land on the wall's plane.
- **The toggle opening** is a small rectangle at the centre, the toggle's lever passing through it (NEMA WD 6 p. 7).
- **The screws:** two #6-32 UNC oval-head machine screws, the holes countersunk for them (NEMA WD 6 p. 1 note 2 and p. 7 note 1: "Plate mounting holes to be counter-sunk for # 6-32 UNC, oval head machine screw").
- **Ribs** behind the face are optional on non-metallic plates, and must clear the device (NEMA WD 6 notes 3 and 2).
- **The code:** a switch's faceplate must "completely cover the opening and, where the switch is flush mounted, seat against the finished surface" (NEC 404.9(A); IRC E4001.11). A faceplate of insulating material must be noncombustible and at least 2.54mm (0.100in) thick, unless "formed or reinforced to provide adequate mechanical strength" (NEC 404.9(C)).

## A single-gang toggle plate (published sizes)

| What | Value | Source |
|---|---|---|
| Width, standard | 2.740in (69.6mm) minimum; 2-3/4in (69.9mm) nominal | NEMA WD 6 p. 1 (A); Kyle; Archtoolbox; Leviton 80701 |
| Height, standard | 4.490in (114.0mm) minimum; 4-1/2in (114.3mm) nominal | NEMA WD 6 p. 1 (B); Archtoolbox ("4.490″"); Kyle |
| Size tolerance (a seller's) | ±0.0313in (±0.8mm) | wallplate.store **(single source)** |
| Jumbo (oversize) plate | 3-1/2 × 5-1/2in (88.9 × 139.7mm) | Kyle; Archtoolbox |
| Toggle opening | 0.401in wide × 0.925in tall minimum (10.19 × 23.50mm), corner radius 0 | NEMA WD 6 p. 7 (W, L, R) |
| Toggle opening, as made | 13/32 × 15/16in (10.3 × 23.8mm); Leviton 0.406 × 0.942in (10.3 × 23.9mm) | Kyle; Leviton 80701 |
| Screw centres | 2.375in (60.33mm), on the vertical centre line, centred on the opening | NEMA WD 6 p. 7 (C); Kyle ("2-3/8" apart"); wallplate.store |
| Screws | #6-32 UNC oval head, slotted, 1/2in long for toggle plates | NEMA WD 6 note; Kyle (screw page) |
| Screw hole | countersunk; a plate seller's: 5/16in (7.9mm) across at the top, 3/16in (4.8mm) at the bottom | NEMA WD 6 note; Kyle **(single source for the sizes)** |
| Depth (skirt) | 5/32in (4.0mm); Leviton 0.22in (5.6mm), listed elsewhere as "1/4 in thickness" | Kyle; Leviton 80701 |
| Material (bought plates) | thermoplastic nylon (Leviton "molded nylon for maximum resistance to impact") | Leviton 80701 |

The #6-32 oval-head screw (ASME B18.6.3): major diameter 0.138in (3.51mm); head 0.279in (7.09mm) across at most (sharp edge), 0.244in (6.20mm) at least; the countersunk side 0.083in (2.11mm) tall; total head height 0.128in (3.25mm) at most; the head's angle 82° (torqbolt's ASME B18.6.3 table). Clearance drills: #27, 0.1440in (3.66mm) close fit; #25, 0.1495in (3.80mm) free fit (AeroElectric tap and clearance drill chart).

## Choices and decision rules

- **Standard, not jumbo:** standard size unless the wall round the box is damaged or the box is off-square; a jumbo plate covers more (Kyle; Archtoolbox). The user asked for an ordinary switch in an ordinary wall: standard.
- **Toggle, device mount:** a toggle switch takes a toggle plate on 2.375in centres; a Decora (rocker) device takes a 1.310 × 2.630in opening and different screw positions (Archtoolbox; NEMA WD 6). The user said "the standard toggle kind".
- **Material:** bought plastic plates are nylon because it does not crack (Leviton); thermoset (urea) plates crack when overtightened (wallplatewarehouse: over-tightening "causes cracks"). In print, PETG over PLA for toughness and creep (R §7). A printed plate is not a listed, noncombustible faceplate (NEC 404.9(C)): the docstring should say so.
- **How it seats:** both the rim and the pads round the screws are in the wall's plane, so the screws pull the plate flat onto the yoke and the wall. A plate whose rim stands proud of the screw pads bows when tightened ("tight in the middle, floating at the corners") and cracks at the holes (wallplatewarehouse; the plate-fixing advice in the sources list).
- **Print orientation:** the face down on the bed: the face is the largest flat face, comes out flat and smooth, and the skirt and ribs build up from it with no overhang (R §6, a lid "printed outside face down"; designing-for-fdm). The countersink then opens toward the bed; its 82° cone leans 41° from the vertical, under the 45° overhang limit (ASME B18.6.3 angle; R §7).

## Rules of thumb

- Outline 2.75 × 4.50in (69.9 × 114.3mm), at least NEMA's 2.740 × 4.490in (NEMA WD 6; Kyle).
- Toggle opening at least 0.401 × 0.925in (10.19 × 23.50mm), as made about 0.406 × 0.94in (NEMA WD 6; Kyle; Leviton); in print, add the printer's allowance to the minimum so the hole comes out at least that size (fitting-parts: size from the mating part).
- Screws 2.375in (60.33mm) apart, centred on the opening (NEMA WD 6).
- A screw hole: the #6-32 clearance (3.66 to 3.80mm, close to free fit) plus the printer's allowance, countersunk at 82° to the head's 7.1mm (AeroElectric; ASME B18.6.3).
- Face 2.54mm (0.100in) or thicker, or ribbed (NEC 404.9(C)); printed walls at least three lines, 1.2mm, typical, and 2mm round a screw that clamps (designing-for-fdm walls; R §6).
- Depth (face to wall) 4 to 6mm (Kyle 4.0mm; Leviton 5.6mm).
- The screws' reach: a 1/2in (12.7mm) screw passes the plate at its hole and the yoke and still engages the yoke's thread by three or more threads (3 × 0.794mm = 2.4mm), typical: so the plate is no thicker at the screw than about 12.7 − the yoke − 2.4mm.
- Tighten "snug and flush", no more (wallplate.store's replacement guide; wallplatewarehouse).
- The first layer's flare (elephant's foot) chamfered 0.4 to 0.5mm on the bed face's edge, typical (designing-for-fdm).

## Common beginner mistakes

- A flat slab with no skirt, which rocks on the yoke's ears and the wall's texture, or a skirt deeper than the screw pads so the screws bow the plate (wallplatewarehouse; NEC 404.9(A)).
- The toggle opening sized to the lever, not to NEMA's opening, so the toggle rubs in one position (NEMA WD 6).
- Screw holes on a guessed spacing instead of 2.375in, or plain holes with no countersink, so the oval head stands proud and the plate cracks as it is drawn down (NEMA WD 6 note).
- Thin plastic round the screw holes, which cracks (the printed-switch-plate advice in the Instructables and Bambu threads: 2 to 3mm walls, PETG).
- A plate so thick at the screws that the old 1/2in screws no longer reach the yoke's thread.
- A Decora outline or a jumbo plate where a toggle, standard plate was asked for (Archtoolbox).
- Printed face up on its skirt, so the face is the rough top surface and the skirt's rim, the face that must seat, is the first layer with its flare.

## Checklist

- [ ] The outline is 2.75 × 4.50in (69.9 × 114.3mm), not under NEMA's 2.740 × 4.490in, with its corners and front edge rounded or bevelled.
- [ ] One toggle opening at the centre, at least 0.401 × 0.925in (10.19 × 23.50mm) as printed.
- [ ] Two screw holes on the vertical centre line, 2.375in (60.33mm) apart and centred on the opening, each a #6-32 clearance, countersunk for the 82° oval head.
- [ ] A skirt round the edge whose rim and the bearing pads round the two screws lie in one plane, the wall's, 4 to 6mm behind the face; ribs, if any, clear the switch.
- [ ] The face is 2.54mm or thicker (or ribbed), and the plastic round each screw hole is 2mm or more.
- [ ] The old 1/2in #6-32 screws still reach the yoke's thread through the plate.
- [ ] Printed face down, PETG, white; the docstring says it is not a listed faceplate.
- [ ] NEMA WD 6 is named and every dimension it fixes is a named constant with its source.

## How people ask

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "light switch cover", "switch plate", "toggle plate" | a single-gang toggle wall plate | NEMA WD 6 standard size, toggle opening (Kyle; Archtoolbox) |
| "the flip switch kind", "the standard toggle kind" | not a Decora or rocker | toggle opening 0.401 × 0.925in min (NEMA WD 6) |
| "it doesn't sit flat", "the corners stick out" | the rim and the screw pads not in one plane, or a bowed plate | seats against the finished surface (NEC 404.9(A)) |
| "it cracked when I screwed it on" | overtightened, or a thin or brittle plate | nylon or PETG, countersunk holes, snug not tight (Leviton; wallplatewarehouse) |
| "bigger plate to hide the hole" | a jumbo or midway plate | 3.5 × 5.5in jumbo (Kyle) |

## Sources

- ANSI/NEMA WD 6-2016, *Wiring Devices, Dimensional Specifications*: p. 1, single-gang wallplate A 2.740in min, B 4.490in min, notes (holes countersunk for #6-32 UNC oval-head machine screws; ribs optional on non-metallic plates, clearing the device); p. 7, wallplate dimensions for toggle switch devices: W 0.401, L 0.925 (min), R 0, C 2.375. Read from https://archive.org/details/NEMA-WD-6-2016 (the item's OCR text, `ANSI-NEMA WD 6-2016_djvu.txt`).
- NFPA 70 (NEC) 404.9(A) faceplates seat against the finished surface; 404.9(C) insulating faceplates noncombustible and 2.54mm (0.100in) thick or reinforced: quoted at https://mypdh.engineer/lessons/404-switches/
- International Residential Code E4001.11, faceplates (the same words as NEC 404.9(A)): https://up.codes/s/snap-switch-faceplates
- Kyle Switch Plates, "Switch plate size reference" (standard 2-3/4 × 4-1/2in, 5/32in deep; jumbo 3-1/2 × 5-1/2in; toggle opening 13/32 × 15/16in; toggle screws 2-3/8in apart; screw hole 5/16in tapering to 3/16in): https://www.kyleswitchplates.com/switch-plate-size-reference-information/
- Kyle Switch Plates, "Switch plate screw size and spacing" (6-32 oval head; 1/2in for toggle plates; device mount 2.38in): https://www.kyleswitchplates.com/switch-plate-screw-size-spacing-length-options/
- Archtoolbox, "Electrical faceplate types and dimensions" (4.490in height; toggle opening 0.401 × 0.925in; Decora 1.310 × 2.630in; jumbo 5.50in; NEMA WD 6): https://www.archtoolbox.com/electrical-faceplate-types-and-dimensions/
- wallplate.store, "Toggle switch wall plate size reference guide" (0.401 × 0.925in opening; 2.375in centres; ±0.0313in): https://wallplate.store/pages/toggle-switch-wall-plate-size-reference-guide
- Leviton 80701 nylon 1-gang toggle wallplate (2-3/4 × 4-1/2in; cutout 0.942 × 0.406in; 1/4in thick; molded nylon): https://www.standardelectricsupply.com/LEVITON-80701-W-Wallplate and https://leviton.com/products/80701-w
- ASME B18.6.3 slotted oval countersunk head machine screws, #6 row (head 0.279 / 0.244in; side height 0.083in; total height 0.128in), (the page's table gives no angle; the 82° head angle of ASME B18.6.3's oval heads is from search summaries of the standard's tables, **single source** in this research): https://torqbolt.com/asme-b18-6-3-slotted-oval-countersunk-head-machine-screws-dimensions-standards-specifications
- AeroElectric Connection, tap and clearance drill sizes (6-32: #27 0.1440in close, #25 0.1495in free): http://www.aeroelectric.com/Reference_Docs/Misc_Pdf/Tap_and_Clearance_Drill.pdf
- Wall Plate Warehouse, "Fixing loose or broken wall plates without rewiring" (over-tightening causes cracks; recessed boxes; spacers): https://wallplatewarehouse.com/blogs/news/fixing-loose-or-broken-wall-plates-without-rewiring
- wallplate.store, "How to replace a wall plate" (snug and flush; overtightening cracks plastic): https://wallplate.store/blogs/news/how-to-replace-a-wall-plate-in-under-5-minutes-quick-safe-amp-clean
- Printed switch plates and screw holes in print (2 to 3mm walls round screws, PETG, do not overtighten): https://www.instructables.com/3D-Print-Light-Switch-Covers/ and https://forum.bambulab.com/t/how-to-design-screw-holes-for-3d-printing/217352 (seen via search summaries; the pages did not render to the fetch tool).
- `docs/superpowers/research/2026-10-01-construction-conventions.md` §6 (printed enclosures: lid printed outside face down, walls 2mm) and §7 (functional printed parts: PETG, orientation), cited as R §6 and R §7; aicad's `designing-for-fdm` numbers for walls and the bed chamfer.
