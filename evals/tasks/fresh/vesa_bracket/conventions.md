# Conventions: a machined aluminium bracket that hangs a VESA 100 monitor under an 18mm plywood shelf

Date: 2026-10-04
Purpose: the fresh task `vesa_bracket`'s research: how a monitor is conventionally hung from its VESA holes (the standard's pattern, pad, screws and weight class), how a bracket is fixed to the underside of an 18mm plywood shelf (screw withdrawal against through-bolting), and the safety margin a mount is rated to, so the reference's must-haves rest on sources and not on memory. Never shown to an agent.

Method: the VESA Flat Display Mounting Interface Standard (FDMI) Version 1, Rev. 1 itself, read as text (Part D, Section 5, and the Section 1.3 parts table); a monitor maker's user guide (Dell P2422H, a 23.8-inch VESA 100 monitor) and Dell's note on third-party VESA mounts; the USDA Wood Handbook's chapter on fastenings (wood screw withdrawal, plywood, allowable loads), read as text; an under-cabinet VESA mount's listing (Mount-It MI-4211); OSHA's computer-workstation eTool on monitor placement; the 6061 alloy's properties; aicad's `machining-parts` numbers (ISO 273 clearances, DIN 974-1 counterbores, tap drills) and section 11 of `docs/superpowers/research/2026-10-01-construction-conventions.md` (CNC design for manufacture), cited as R §11. Dell's guide refused the fetch tool; Dell's figures were read from search listings of the guide. Claims backed by only one source are marked **(single source)**; a number with no source is marked `typical`.

---

## Conventional structure

- **The display carries four tapped holes; the mount carries a pad with four clearance holes.** FDMI Part D: the display has a four-hole pattern of M4 threads (4mm, 0.7 pitch) on 100 × 100mm (or 75 × 75mm for smaller displays), at the display's horizontal and vertical centre lines; the mounting device provides a flat **interface pad** with four 5mm holes, and four M4 × 10mm screws join them (FDMI §5.2.1, §5.2.2, §5.2.3, §5.6).
- **The pad sits on a flat area of the display's back.** The display gives a flat area 117 × 117mm (corner radius 0 to 7mm) round the 100mm pattern, flush, recessed up to 10mm or raised up to 10mm; the pad is 115 × 115mm with 6mm corner radii, so it fits inside that flat area (FDMI §5.2.5 to §5.2.7, §5.6).
- **Screw length belongs to the pad.** FDMI's screw is 10mm long for a 2.6mm (12 gauge) steel pad, so about 7.4mm of it enters the display; a thicker pad needs a longer screw by the same amount, never a longer reach into the display (FDMI §5.6 pad thickness and screws; Wikipedia's VESA mount summary of the same table: "screws ... as long as the bracket is thick plus the length given").
- **An under-shelf mount is a ceiling mount.** The bracket's top plate is fixed to the shelf's underside and a drop carries the pad; the monitor's whole weight pulls the shelf fixings straight out of the plywood (withdrawal), and the monitor's centre of gravity, forward of the pad, adds a moment that pries the fixings nearest the pad harder (Wood Handbook ch. 7 on withdrawal; statics, `typical`). Commercial under-cabinet VESA mounts are made for exactly this: Mount-It's MI-4211 takes VESA 75 and 100, 44lb, and lists "cabinet bottoms (solid wood, plywood ¾"+ ...)" among its surfaces (Mount-It listing).
- **Fixings into the plywood:** through-bolts (a bolt through the shelf, a large washer and a nut, a locking nut preferred) or wood screws into the shelf's face, never into its edge (Wood Handbook; users' practice for under-cabinet mounts, Home Depot MI-4200 reviews **(single source, user reports)**).

## The numbers for this monitor

| What | Value | Source |
|---|---|---|
| Hole pattern | 100 × 100mm, ±0.25mm | FDMI §5.2.1, §5.6 |
| Thread in the display | M4 × 0.7 | FDMI §5.2.3 |
| Hole in the pad | 5mm (4 off) | FDMI §5.6 |
| Pad | 115 × 115mm, 6mm corner radii, 2.6mm steel (other materials allowed if the dimensions are kept) | FDMI §5.6 and its note |
| Flat area on the display | 117 × 117mm, 0 to 7mm corner radii | FDMI §5.2.5, §5.6 |
| Recess or boss of the display's interface | up to 10mm deep or 10mm proud | FDMI §5.2.6, §5.2.7 |
| Screws | 4 × M4 × 10mm (for the 2.6mm pad), so about 7.4mm into the display | FDMI §5.2.3, §5.6; Wikipedia VESA mount |
| Part D's range | 12 to 22.9in diagonal, up to 14kg | FDMI §1.3.4, §5.1 |
| A 24in display by diagonal | Part E (23 to 30.9in, up to 22.7kg), but the display maker chooses the part; most 24in monitors carry MIS-D 100 | FDMI §1.3.5, §1.3.7; Dell P2422H guide (23.8in, VESA 100, M4 × 10) |
| Label | "VESA MIS-D, 100, C" | FDMI §5.4 |
| The user's monitor | 4kg (given), so 39N | U |
| A 24in 16:9 panel | about 531 × 299mm of picture (from the 609.6mm diagonal); the case about 540 × 320 × 50mm | geometry; case `typical` |

## Choices and decision rules

- **The pattern is the standard's, the user gave it:** 100 × 100mm, M4, a 5mm pad hole, the pad within 117 × 117mm. No hole is sized by eye: the pad hole is the standard's 5mm (or an ISO 273 M4 clearance: 4.5mm medium, 4.8mm coarse), which takes up the ±0.25mm hole tolerance (FDMI §5.6: "5 mm" holes; ISO 273 via `machining-parts` numbers).
- **Screw length:** pad thickness at the hole plus about 7.4mm, never more than the display's thread (FDMI's 10mm screw in a 2.6mm pad). A thick machined plate is spot-faced or counterbored at the holes, or the screw length is stated for its thickness; over-long screws can reach inside the display (MountSpec's screw guide; FDMI) **(the damage claim is from a secondary guide)**.
- **Fixings into 18mm plywood, by preference:**
  1. **through-bolts** (M5 or M6, or 1/4-20), a large or penny washer under the nut on the shelf's top, a nyloc nut; the wood then fails only by crushing under the washer, and nothing depends on thread in plywood (Wood Handbook ch. 7, bolts bear on wood; under-cabinet installers' practice **(single source)**);
  2. **threaded inserts or T-nuts** in the shelf, for a bracket that comes off often (`typical`);
  3. **wood screws** into the shelf's face, at most about 15mm long so 3mm or more of the 18mm is left (`typical`), with the withdrawal worked out (below). Never into the plywood's edge: withdrawal from a board's edge is lower than from its face (Wood Handbook, particleboard: K = 31.8 edge against 41.1 face) and plywood edges split along the plies (`typical`).
- **Safety margin:** design the bracket and its fixings for about four times the monitor's weight. Dell rates the wall bracket for its P2422H (3.39kg without stand) at a minimum load-bearing capacity of 13.56kg, exactly 4 ×, and requires a UL, CSA or GS-listed bracket (Dell P2422H guide; Dell's third-party VESA note gives 14kg for its gaming monitors). IEC 62368-1 §8.7 tests wall and ceiling mounting means with an added downward force of three times the equipment's weight, so four times in all **(single source, via a test-report summary)**.
- **One piece or two:** a one-piece L (shelf plate, drop, pad), the monitor screwed on after the bracket is up; or a two-piece bracket whose pad is screwed to the monitor on the desk and then hooks onto the shelf part and is locked by a screw, the convention of quick-release VESA plates (`typical`). The two-piece suits a monitor that is hard to hold up while four screws go in.
- **Where it hangs:** the drop sets the screen's height; OSHA puts the top of the screen at or slightly below eye level, its centre 15 to 20° below horizontal eye level, 50 to 100cm from the eye, tilted 10 to 20° (OSHA eTool). The shelf's height above the desk is not given: the drop is a param, assumed and stated.

## Rules of thumb

- Load: 4kg is 39N; four times is 157N (16kg) (`typical` arithmetic on U and Dell's 4 ×).
- Wood screw withdrawal from the side grain of seasoned wood, ultimate: p = 108.25 G² D L (N; G specific gravity, D shank diameter in mm, L threaded penetration in mm), with a lead hole about 70% of the root diameter in softwoods (Wood Handbook eq. 7-10a). Plywood holds nails 15 to 30% less than solid wood of the same thickness (Wood Handbook, "Fastening of plywood"). The allowable long-term load is about one-sixth of the ultimate (Wood Handbook, "Allowable loads", said of nails).
- Worked: a #8 screw (4.17mm shank, Wood Handbook Table 7-9) with 14mm of thread in plywood of G about 0.5 (`typical` for softwood plywood): 108.25 × 0.25 × 4.17 × 14 ≈ 1580N ultimate in solid wood, about 1100 to 1340N in plywood, about 185 to 225N allowable per screw. Four such screws allow about 750N against the 157N needed, before the prying moment (`typical` arithmetic on the Wood Handbook).
- The prying moment: with the monitor's centre of gravity a distance e in front of the drop (about half the case's depth plus the pad: about 30 to 40mm, `typical`), the fixings nearest the drop take W/n plus W·e divided by the spacing of the fixing rows (`typical` statics). A wide fixing pattern (rows 60mm or more apart, `typical`) keeps it small.
- End grain: screws there hold about 75% of side grain (Wood Handbook); the shelf's face is side grain of its face veneers.
- 6061-T6: yield 276MPa, ultimate 310MPa, shear 207MPa (6061 alloy article, citing ASM). At 157N and e = 40mm the moment at the L's corner is about 6.3Nm; a 100mm-wide, 5mm plate there sees about 15MPa (`typical` arithmetic): strength is not the limit; stiffness (the screen must not bounce when the desk is knocked) and the fixings are.
- CNC: inside corners radiused at least the cutter's radius × 1.3; walls 0.8mm or more in metal; standard drill sizes; ±0.1mm default tolerance (R §11). Clearance holes ISO 273 medium: M4 4.5mm, M5 5.5mm, M6 6.6mm; DIN 974-1 counterbores M4 8mm, M5 10mm, M6 11mm (`machining-parts` numbers). Outside edges broken 0.2 to 0.5mm (`machining-parts` numbers, `typical`).

## Common beginner mistakes

- A hole pattern measured by eye or holes drilled at 4mm, so the M4 screws will not start in all four holes; or holes off the 100mm square by more than the 5mm hole takes up (FDMI §5.6).
- A pad larger than the display's 117 × 117mm flat area, so it rocks on a curved back, or one that sits on the display's raised or recessed interface wrongly (FDMI §5.2.5 to §5.2.7).
- Screws too long for a thick machined plate's thickness, driven into the display; or too short in a thick plate, so they barely catch (FDMI's 10mm in 2.6mm).
- Short wood screws into plywood carrying the whole monitor in withdrawal, with no calculation; or screws into the plywood's edge (Wood Handbook).
- Wood screws so long they come through the top of an 18mm shelf.
- Ignoring the monitor's centre of gravity: the fixings nearest the drop are pried, not just pulled.
- A bracket strong enough but springy, so the screen wobbles every time the desk is touched (`typical`).
- No thought for putting it up: the monitor held at arm's length under a shelf while four screws are driven blind (`typical`).
- Sharp machined edges and corners left at head height under a shelf (`machining-parts` numbers).
- A monitor whose top edge or cables hit the shelf, or whose ports are blocked by the drop (FDMI §10 keeps cables out of the mounting area; `typical`).

## Checklist

- [ ] The pad has four holes on a 100 × 100mm square (±0.25mm), each 5mm (or an ISO 273 M4 clearance), centred on the pad, and the pad is no larger than 115 × 115mm with its corners rounded, so it sits within the display's 117 × 117mm flat area.
- [ ] Four M4 screws, each as long as the pad is thick at its hole plus about 7.4mm (10mm into a 2.6mm pad), stated; a thick plate is spot-faced or counterbored at the holes, or the screw length is stated for its thickness.
- [ ] The standard named: VESA FDMI, Part D, MIS-D 100.
- [ ] The shelf fixings: through-bolts with large washers and locking nuts (preferred), or inserts, or face screws no longer than about 15mm with their withdrawal worked out from a named source; none in the plywood's edge.
- [ ] A design load of about four times the monitor's weight (16kg, 157N) stated with its source, and the fixings' worst tension (including the moment of the monitor's centre of gravity) and the bracket's corner checked against it.
- [ ] The L's corner stiffened (a gusset, ribs or a thicker section), its inside corner radiused.
- [ ] The monitor, as a part, clears the shelf's underside and the bracket everywhere; its top edge below the shelf with room for cables.
- [ ] The installation order stated, every screw and bolt reachable with a driver or spanner in that order.
- [ ] Machined from a named stock in named setups; inside corners radiused; every outside edge broken.

## How people ask

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "hang my monitor under a shelf / cabinet", "ceiling mount for a monitor" | an under-shelf VESA mount | shelf plate, drop, VESA pad; fixings in withdrawal (Mount-It listing; Wood Handbook) |
| "the usual VESA holes, 100 by 100" | MIS-D 100 | 4 × M4, 5mm pad holes, 115mm pad (FDMI §5.6) |
| "will screws hold in plywood" | withdrawal | through-bolt, or work out withdrawal (Wood Handbook) |
| "what screws for my monitor" | M4 length | pad thickness plus about 7.4mm (FDMI) |
| "safe every day", "won't fall" | a margin | about 4 × the weight (Dell P2422H; IEC 62368-1 §8.7) |
| "too high / too low to see" | screen height | top at or below eye level (OSHA) |

## Sources

- VESA, Flat Display Mounting Interface Standard (FDMI) Version 1, Rev. 1, January 16 2006: §1.3.4 and §1.3.5 (parts by diagonal and weight), §1.3.7 (the maker chooses the part), §5.2.1 to §5.2.7 (100 × 100mm and 75 × 75mm, ±0.25mm, M4 × 0.7 × 10mm screws, flat area 117 × 117mm, recess and boss up to 10mm), §5.4 (label), §5.6 (pad 115 × 115mm, 6mm R, 2.6mm steel, 5mm holes), §11 (good engineering practice): https://glenwing.github.io/docs/VESA-FDMI-1.1.pdf
- VESA mount (summary of the FDMI table, MIS-D 100: M4, 14kg, the screw "as long as the bracket is thick plus the length given"): https://en.wikipedia.org/wiki/VESA_mount
- Dell P2422H Monitor User's Guide (23.8in, VESA 100, M4 × 10mm, 3.39kg without stand, a UL/CSA/GS-listed wall bracket with a minimum load-bearing capacity of 13.56kg; seen via search, the PDF refused the fetch tool): https://dl.dell.com/manuals/all-products/esuprt_electronics_accessories/esuprt_electronics_accessories_monitor/esuprt_monitor_p_series/dell-p2422h-monitor_user's-guide_en-us.pdf
- Dell, "Installing a third-party VESA mount on a Dell gaming or Alienware monitor" (VESA 100 × 100, brackets of at least 14kg, spacers where a large plate meets the case): https://www.dell.com/support/kbdoc/en-us/000197983/installing-a-3rd-party-vesa-mount-on-a-dell-gaming-or-alienware-monitor
- USDA Forest Products Laboratory, Wood Handbook (FPL-GTR-113), ch. 7 "Fastenings": wood screw withdrawal eq. 7-10a (p = 108.25 G² D L), lead holes 70% / 90% of the root, end grain 75%, particleboard face and edge (eq. 7-12), plywood 15 to 30% below solid wood, allowable load one-sixth of ultimate, Table 7-9 screw gauges: https://woodweb.com/Resources/wood_eng_handbook/Ch07.pdf
- Mount-It MI-4211 under-cabinet and ceiling TV mount (VESA 75 and 100, 44lb, cabinet bottoms of plywood 3/4in and up, plate 4.13 × 6.5in): https://www.mount-it.com/products/mount-it-under-cabinet-ceiling-tv-mount-lcd-cm211
- Home Depot reviews of the Mount-It MI-4200 under-cabinet mount (users through-bolting cabinet bottoms with 1/4-20 bolts, washers and nylon locking nuts; supplied lag screws too long for a cabinet bottom): https://www.homedepot.com/p/reviews/mount-it-Under-Cabinet-and-Ceiling-TV-Mount-for-23-in-Screens-MI-4200/317535997/1
- IEC 62368-1, clause 8.7 "Equipment mounted to wall, ceiling or other structure" (the added force of three times the equipment's weight; via test-report summaries): https://www.crestron.com/getmedia/5630312b-5af4-4d87-bd4e-eb3a0dc47c10/pc_2149-CB_Report_USB-EXT-2-1G
- MountSpec, "VESA screw sizes: M4 vs M6 vs M8 TV mount screws and safe lengths" (length is the plate and spacers plus the thread depth; over-long screws can damage the display; seen via search): https://mountspec.com/guides/tv-mount-screw-sizes/
- OSHA, Computer Workstations eTool, Monitors (50 to 100cm, top at or below eye level, centre 15 to 20° below, tilt 10 to 20°): https://www.osha.gov/etools/computer-workstations/components/monitors
- 6061 aluminium alloy (6061-T6: yield 276MPa, ultimate 310MPa, shear 207MPa): https://en.wikipedia.org/wiki/6061_aluminium_alloy
- ISO 273 clearance holes (M4 4.5mm, M5 5.5mm, M6 6.6mm medium), DIN 974-1 counterbores and ISO 261 tap drills: `src/aicad/skills/machining-parts/resources/numbers.md`.
- `docs/superpowers/research/2026-10-01-construction-conventions.md` §11 (CNC design for manufacture), cited as R §11.
