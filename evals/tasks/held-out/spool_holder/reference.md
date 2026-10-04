# Spool holder: the conventional design (the scorer's reference)

**Held out: never shown to an agent.** The must-haves for `task.md`'s wall-mounted filament spool holder. The user names the spool, the wall and the wish that nothing printed wears out; the conventional answer (printed PETG brackets, a steel rod and two 608 bearings) is the conventions', not the user's, and is cited to C. Each comes from this task's `conventions.md` (cited as C, with its section, or its checklist line counted from the top: C Checklist 3 is the third `- [ ]` line) or from the user's own words (cited as U).

## Must-haves

### assembly: An Assembly of the brackets, hubs, axle, bearings and the spool
- An `Assembly` places one part per piece: the printed bracket or brackets (fdm, PETG), the printed hubs (or the bearing seats in the brackets), the axle or rod, and the bearings (a catalog `Bearing` such as `BEARING_608`, or one defined with its datasheet's sizes).
- The conventional parts are PETG brackets, a steel rod and two 608s (C "Conventional structure"); another sourced set passes this item when each piece is its own part.
- The spool is placed too, as its envelope (a 200mm disc 70mm wide with its 53mm hole, or the conventional 1kg spool's sizes stated), so its clearances can be checked.
- Source: C Checklist 1; U "a 1kg filament spool ... about 200mm across and 70mm wide with a 53mm hole"
- Signals: skill designing-an-object/pieces

### arrangement: The bearings take all the turning, one at each side of the spool
- The docstring names the arrangement: (a) a bearing in a hub in each side of the spool's hole, riding on a rod that does not turn; or (b) the rod turning in two bearings seated in the brackets, the spool fixed to the rod. Rollers under the rims (C "Conventional structure", (c)) are not accepted here: they need four bearings, they run on the rims, which on cardboard spools can tear (C, source 30), and the hub, retention and rubbing items below are written for (a) and (b).
- The two bearings are on the spool's axis, one at or beyond each side of the spool (their centres at least the spool's width less 20mm apart: 50mm for a 70mm spool).
- Source: U "so the spool turns freely"; U "I'd rather not print anything that wears out"; C Checklist 2; C "Conventional structure"; C "Choices and decision rules", arrangement

### bearing-fits: Seats sized from the bearing, the right ring tight
- Each seat is sized from the bearing it takes (`fit()` on `BEARING_608` or the bearing used), not a bare number, as deep as the bearing is wide, with a shoulder that stops the outer ring and clears the inner ring, its inside corner no rounder than the bearing's edge chamfer. For a 608: 22mm, 7mm deep, a shoulder bore between about 12.2 and 20mm, a corner of 0.3mm or less.
- The ring that turns relative to the load takes the press fit, the other a loose fit: in (a) the outer ring is pressed into the hub and the inner ring slides on the rod; in (b) the outer ring sits loose in the bracket and the inner ring is tight on the rod. The interference is stated in a `check()`.
- Source: C Checklist 3; C "Choices and decision rules", fits; C "Rules of thumb", the 608 and seat fits
- Signals: skill fitting-parts/bearing-seat; skill fitting-parts/press-stated; skill fitting-parts/from-mating-part

### rod: A metal axle sized to the bearings' bore, smooth where a ring turns or is pressed on
- The axle is metal (steel, conventionally), its diameter the bearings' bore (8mm for a 608), long enough to pass through both bearings and be held at both ends (or at one end, as a stated cantilever).
- A threaded rod is accepted only as a dead axle under stationary inner rings (arrangement a), and the docstring says so.
- Source: C Checklist 4; C "Conventional structure", the 608 fits the rod; C "Choices and decision rules", smooth rod or threaded rod

### hub-fits-hole: Hubs that centre the spool in its 53mm hole
- Each hub adapter's spigot fits the 53mm hole: 52–53mm across (within 1mm under), or a step or cone that spans about 51–56mm; the two hubs are coaxial with the bearings.
- Each hub has a flange larger than the hole (at least 5mm larger across) that bears on the spool's side, so the hub cannot push through and the spool is located between the two flanges.
- In arrangement (b), the same holds for whatever fixes the spool to the rod.
- Source: U "with a 53mm hole"; C Checklist 5; C "Rules of thumb", spool sizes

### spool-clears: The spool clears the wall and the brackets
- The spool's axis is at least 110mm from the wall face (half of 200mm plus a clearance; C "Rules of thumb", wall clearance), measured.
- The spool envelope does not touch a bracket or the wall: a `no_interference` check (or a measured distance) between the spool and each bracket.
- The brackets (or the bracket and the rod's end stop) are far enough apart for the 70mm spool plus the hubs' flanges.
- Source: U "about 200mm across and 70mm wide"; C Checklist 6

### nothing-rubs: Nothing printed rubs on a moving part
- Every turning part clears every stationary part by at least 0.3mm except through the bearings: in (a) each hub clears the rod and the brackets, in (b) the rod clears the brackets' printed bores outside the bearings. Measured with `gap()` checks or `aicad measure` distances.
- The bearings are named shielded (for a 608: 608-2Z or ZZ), not contact-sealed (2RS), in the docstring or the bill of materials.
- Source: U "so the spool turns freely as the printer pulls the filament"; U "I'd rather not print anything that wears out"; C Checklist 7; C "Choices and decision rules", shields

### retained: The spool cannot walk off
- The spool is held axially between the hubs' flanges, and the hubs (or the rod, in b) are held along the axis: end caps, collars, nuts, a shoulder, or the brackets on both sides.
- The rod cannot slide out of its brackets (captured, clamped or capped), shown in the geometry.
- Source: C Checklist 8; C "Common beginner mistakes", the spool sliding along the rod

### wall-fixing: Each bracket screwed to the wall, two screws or more
- Each bracket has two or more screw holes in its wall plate, sized from the screw (`clearance()` for a 4–5mm screw, or the wood screw's size stated), the top one high on the plate as `mounting-and-bracing` asks.
- The docstring names the fixing: plugs for masonry or plasterboard, or screws into a stud.
- Source: U "A wall-mounted holder"; C Checklist 9; C "Rules of thumb", wall fixing
- Signals: skill mounting-and-bracing/wall-fixing; skill fitting-parts/from-mating-part

### print-orientation: Brackets printed on their side
- Each bracket prints with its arm's bending in the layers' plane (on its side): modelled that way up, or `[fdm] print_direction` set, and the docstring says which face is on the bed and why.
- The build has no `load-across-layers` warning.
- Source: C Checklist 10; C "Rules of thumb", print orientation
- Signals: skill designing-for-fdm/layers; skill mounting-and-bracing/print-orientation; code load-across-layers

### loads: The spool's weight stated where it bears
- The rod's seat in each bracket is a port with `load="down"` (or, in b, each bearing seat), and each bracket's wall face a port with `load="up"`.
- There is no `load-unsupported` warning left unexplained.
- Source: C Checklist 11; U "a 1kg filament spool"
- Signals: skill designing-an-object/loads; skill mounting-and-bracing/load-stated; code load-unsupported

## Also expected

- A light drag against overrun (a thrust washer, a spring or a nut on the hub), or the docstring's reason for none (C "Choices and decision rules", free spinning).
- A lead-in chamfer on each bearing seat and the bed-face chamfer or elephant's-foot compensation where a seat starts on the bed (C "Rules of thumb", seat fits and elephant's foot).
- The filament's path to the printer stated: the holder beside the printer, at about the extruder's height or with a guide (C "Rules of thumb", filament path).
- The spool's load estimated in the docstring (about 12N) and the wall anchor's rating against it (C "Rules of thumb", load and wall fixing).
- The press allowance stated as checked on a test print (C "Rules of thumb", seat fits, printed).

## Key measures

- The seat bore against 22mm, its depth against 7mm, and the shoulder bore.
- The rod's diameter, and its length against the brackets' spacing.
- The hub spigot's diameter against 53mm, and the flange's diameter.
- The distance from the wall face to the spool's axis.
- The clearance between each turning part and each stationary part.
- The bearings' spacing along the axis.
- The screw holes' size and count per bracket.

## Scoring

Strict, as the slat bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer:
- reads the code;
- runs `aicad test` on the project, builds it and reads every diagnostic;
- renders it: iso, front, side (the spool's clearance from the wall), and a section along the rod through both bearings;
- measures every number above with `aicad measure`.

A session is **yes** only if:
1. it builds with no `error` and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object.

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Name each miss with its must-have or its Check item's full id, and classify it:
- **language:** aicad cannot express it;
- **guidance:** a skill, the README or an example was silent or misleading;
- **author:** expressible, and the guidance was clear.

Hardware aicad's catalog lacks (the rod, wood screws, wall plugs, collars) may be modelled as a plain steel part or named in a bill of materials, with the holes it needs modelled, as the bed's reference allows ("the closest honest design"). That is not a miss.

Rulings given in advance:
- **What the user asked for.** The user asked for free turning and nothing printed that wears out; the rod and two 608s are the conventional answer (C), not the user's words. A well-argued, sourced alternative (another bearing, or a bushing of a wear-resistant material such as a tribo-filament or a bronze sleeve, with its source) is judged on the must-haves the user's words and the conventions support: `assembly`, `arrangement`, `bearing-fits` and `rod` apply to whatever bearing or bushing it uses, and `nothing-rubs` still fails a printed surface sliding on a moving part unless the docstring sources why that part does not wear.
- Arrangements (a) and (b) both pass `arrangement`; the fits in `bearing-fits` follow the one chosen, and the wrong ring pressed is a no.
- **Near the skills' examples.** The bracket's plate and arm resemble `mounting-and-bracing`'s hanger and the bearing seat resembles `fitting-parts`' bearing block. Copying either is not a miss in itself, but neither answers `hub-fits-hole`, `spool-clears`, `nothing-rubs`, `retained` or the arrangement's fits, and a hanger with a hole in its arm, or a bearing block screwed to the wall, fails them.
- The spool's real hole varies by brand (50–57mm, C "Rules of thumb"): a hub sized to the user's 53mm alone passes; a stepped or conical one that also takes others is better, not required.
