# Conventions: machined aluminium bar pulls for kitchen drawers

Date: 2026-10-04
Purpose: the held-out task `drawer_pull`'s research: how a bar pull for a kitchen drawer is conventionally sized and fixed (the hole-centre series, the screws and their length for a 19mm front, the projection and finger clearance), and how such a bar is machined, so the reference's must-haves rest on sources and not on memory. Never shown to an agent.

Method: web search and page reads of handle makers' and sellers' guides and listings (Häfele, Meraki, Super Arbor, Eurofit, The Handle Studio, Touch Handles), the 32mm-system article, ergonomics guides for cabinet hardware, a machining guide for aluminium parts, ISO tables, and section 11 of `docs/superpowers/research/2026-10-01-construction-conventions.md` (CNC design for manufacture), cited as R §11; aicad's `machining-parts` numbers for ISO 273, ISO 261 tap drills and edges. Lee Valley, Häfele UK and Quality Fittings product pages refused the fetch tool; where a figure comes only from a search result's summary it is marked so. Claims backed by only one source are marked **(single source)**.

---

## Conventional structure

- **A bar on two feet (posts)**, standing off the drawer front so the fingers go behind it. The feet carry **blind threaded holes**; the pull is fixed by **machine screws from inside the drawer**, through clearance holes in the front, into the feet (Häfele M4 handle screws; Super Arbor; The Handle Studio). Nothing shows on the pull's face.
- **Hole centres in the 32mm series:** 96, 128, 160, 192, 224 and 320mm, multiples of the European 32mm cabinet system's pitch (96 is 3 pitches, 128 is 4, 160 is 5) (Meraki; 32mm cabinetmaking system). Inch pulls (3in, 4in, 5in) are a separate series: 128mm and 5in are not interchangeable (Super Arbor).
- **Overall length a little longer than the centres:** a 128mm-centre T-bar is typically 168mm long (Eurofit listing: 128mm centres, 168mm long, 12mm bar), so the bar runs past each foot by about 20mm.
- **One pull centred on the drawer front**, horizontal (Touch Handles).

## Choices and decision rules

- **Centres by drawer width:** 96mm for drawers up to about 400mm; 128mm for 400 to 500mm; 160mm for 500 to 600mm; 192 to 224mm for 600 to 900mm (Meraki). Super Arbor gives the same steps in inches (128mm for 18 to 21in drawers). A pull spans about a third to a half of the front (Meraki; Super Arbor).
- **Screw thread:** M4 in Europe (Häfele; The Handle Studio); #8-32 in North America (Super Arbor). This user wrote in millimetres and named 128mm, the European series: M4.
- **Screw length for the front:** long enough to pass the front and engage the pull's thread by about three threads or more (Super Arbor); Häfele's 22mm M4 screws are for 16 to 18mm panels, and stock screws "assume 18mm" fronts (Meraki), so a 19mm front takes the next length, M4 × 25mm (sellers' M4 × 25 for 16 to 19mm fronts, from a search result's summary), or a snap-off screw broken to length (Häfele's 45mm snap-off M4 in 5mm steps down to 20mm, search-result summary).
- **The pull's shape:** a bar on two posts (a T-bar), or a one-piece "bridge" milled from a block; both are conventional. A round bar is typically 12 to 14mm across (Eurofit: 12mm; handles4doors listing title: 14mm).

## Rules of thumb

- Projection (front face of the drawer to the bar's outer face): most bar handles 30 to 40mm (Meraki); 1 to 2.5in, best 1.25 to 1.75in (32 to 44mm) **(Tools Radar, single source for the "best" range)**.
- Finger clearance behind the bar: 20 to 30mm for a comfortable hooking grip (Homestyler) **(single source)**.
- Clearance holes in the front for M4: 5mm (The Handle Studio: "correct size for our M4 fixing screws"); ISO 273 medium for M4 is 4.5mm (machining-parts numbers).
- Thread in 6061 aluminium: about 1.5 × the diameter of engagement, 6mm for M4 (Xinqida; machining-parts: 1.5 to 2 × D); R §11 gives about 3 × D as a design depth and 1.5 × D as the least.
- Tap drill for M4 coarse: 3.3mm (ISO 261 pitch 0.7mm; machining-parts numbers); the drilled hole runs deeper than the thread; a blind hole's depth at most 4 × its diameter recommended (R §11).
- Tapped hole entry chamfered (machining-parts); outside edges broken 0.2 to 0.5mm (machining-parts); curves at the hand of 0.25 to 0.5in radius for comfort **(Tools Radar, single source)**.
- CNC: vertical inside corners radiused, at least the cutter's radius × 1.3 and a third of the depth; walls at least 0.8mm in metal (R §11).

## Common beginner mistakes

- Holes at 5in (127mm) where the drawer is drilled at 128mm, or the reverse (Super Arbor).
- Screws too short for the front, so they catch one thread, or too long, so they bottom in a shallow tapped hole and the pull does not clamp (Super Arbor; Häfele lengths by panel).
- A tapped hole drilled through the grip, so the screw's end shows on the face.
- Too little room behind the bar to get the fingers in (Homestyler; Meraki).
- Sharp machined edges on a part the hand closes on (machining-parts edges; Tools Radar).
- Square inside corners where the feet meet the bar, which a cutter cannot make (R §11).
- Thin feet round the M4 thread, which strip or split (Xinqida thread engagement; R §11 walls).

## Checklist

- [ ] Two threaded holes in the feet, exactly the stated centres apart (here 128.0mm), on the bar's centre line and symmetric about its middle.
- [ ] Overall length near the stated length (here about 160mm), the bar running past each foot equally.
- [ ] Each hole is M4: a 3.3mm tap drill, blind, at least 6mm of thread, the entry chamfered, the thread named.
- [ ] The screw's length suits a 19mm front: length − 19mm gives at least 6mm in the thread and is shorter than the tapped depth (M4 × 25mm with 7mm or more of thread); the front's clearance holes are 5mm.
- [ ] At least 20mm of clear space between the drawer's face and the back of the grip, along the grip; projection 30 to 40mm.
- [ ] The grip is about 10 to 25mm across, every outside edge broken and the grip's edges rounded for the hand.
- [ ] The stock and setups are named; vertical inside corners are radiused to the cutter; no wall under 0.8mm.

## How people ask

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "what size handles for my drawers", "128 or 160" | hole-centre series by drawer width | 96/128/160mm by width (Meraki; Super Arbor) |
| "my new pulls don't line up with the old holes" | 5in against 128mm | measure in millimetres (Super Arbor) |
| "handle screws too short / too long" | screw length for the front | front thickness + about 3 threads; M4 × 25 for 19mm (Häfele; Super Arbor) |
| "can't get my fingers behind the handle" | finger clearance | 20 to 30mm behind; 30 to 40mm projection (Homestyler; Meraki) |
| "what drill for handle screws" | clearance hole | 5mm for M4 (The Handle Studio) |

## Sources

- Meraki, "Cabinet Handle Sizes Centre to Centre: 96 to 320mm Explained" (32mm system, sizes by drawer width, projection 30 to 40mm, fixings assume 18mm): https://shopmeraki.co.uk/cabinet-handle-sizes-centres-proportion-retrofit/
- 32 mm cabinetmaking system (origin of the 32mm pitch): https://en.wikipedia.org/wiki/32_mm_cabinetmaking_system
- Super Arbor, "Cabinet Pull Sizing: CTC, Proportion and Screw Length" (CTC series; 128mm is not 5in; screw length rule; pull about a third of the drawer): https://superarbor.io/blogs/blogs/cabinet-pull-sizing-center-to-center-ctc-screw-length-guide
- Häfele, M4 handle screws (22mm for 16 to 18mm panels; 38mm for 32 to 34mm): https://www.hafelehome.com.au/products/m4-handle-screws
- Häfele snap-off handle screws 022.35.887 (45mm in 5mm steps down to 20mm; search-result summary): https://www.interfitco.com/hafele-snap-off-handle-screws-022-35-887/
- Eurofit, T-bar handle (128mm centres, 168mm long, 12mm bar): https://www.eurofitdirect.co.uk/products/t-bar-handle-length-168mm-128mm-hole-centers-matt-black
- Handles4doors, "Fingertip Design 168mm (14mm Diameter) Bar Cupboard Handle" (listing title only): https://www.handles4doors.co.uk/fingertip-design-168mm-14mm-diameter-bar-cupboard-handle-sss.html
- The Handle Studio, 5mm drill for M4 fixing screws: https://www.thehandlestudio.co.uk/5mm-hss-drill-bit-for-m4-fixings-screws/
- Touch Handles, installation guide (drawer handles horizontal, centred): https://www.touchhandles.com.au/blogs/the-touch-handles-guide/the-ultimate-guide-to-installing-your-cabinet-handles
- Homestyler, "Ergonomic Cabinet Edge Pulls" (20 to 30mm finger clearance): https://www.homestyler.com/article/ergonomic-cabinet-edge-pulls
- Tools Radar, "Ideal Dimensions for Cabinet Handles" (projection 1 to 2.5in; comfort radius): https://toolsradar.com/ideal-dimensions-for-cabinet-handles-explained/
- Xinqida Machining, "Anodized Aluminum Shaft Clamp Design" (1.5 × D thread engagement in 6061; M4 6.0mm): https://www.xinqidamachining.com/anodized-aluminum-shaft-clamp-design-bore-slot-thread-best-practices/
- ISO 273 clearance holes (M4 medium 4.5mm) and ISO 261 tap drills (M4 3.3mm): `src/aicad/skills/machining-parts/resources/numbers.md`.
- Hubs, "How to design parts for CNC machining" (via R §11): https://www.hubs.com/knowledge-base/how-design-parts-cnc-machining/
- `docs/superpowers/research/2026-10-01-construction-conventions.md` §11 (CNC design for manufacture), cited as R §11.
