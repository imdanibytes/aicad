# Construction conventions for common objects

Date: 2026-10-01
Purpose: give aicad short, checkable convention lists per kind of object, so agents and non-expert users build things the way they are conventionally made, not just in a way that builds.

Method: web search and page reads of beginner guides, maker/woodworking forums (Sawmill Creek, LumberJocks, Woodworking Talk, FineWoodworking forum), manufacturer and service-bureau design guides (Hubs, SKF, NSK, Federal Brace), and published standards (ASME B16.5, ASTM F2057). Reddit threads could not be retrieved by the search tool, and the LumberJocks and Woodworking Talk thread bodies sit behind a crawler paywall, so for those forums only the search-result summaries were usable. Claims backed by only one source are marked **(single source)**. Imperial units are kept where the sources use them; 1 in = 25.4 mm.

---

## Cross-cutting findings

1. **Load direction decides orientation.** For shelf brackets, printed parts, snap fits and hooks, the correct design depends on where the load comes from. A geometric check needs a declared load vector (for example "gravity on the shelf's top face") so it can test that the brace or layers resist that load.
2. **Wood moves across the grain, not along it.** Any solid-wood panel wider than about 150 mm (6 in) that is captured on two opposite sides needs a groove, slot or clip, not glue. Rule of thumb: flatsawn wood moves 1/4 in per 12 in of width; quartersawn moves about half that.
3. **End grain does not glue.** Every woodworking corner convention (rabbet, box joint, dovetail, spline, dado, tenon) exists to put long grain against long grain or to add mechanical interlock. A plain glued butt corner is the beginner default and the first thing experienced people correct.
4. **Clearance belongs to the mating part, not the hole.** USB plugs have overmolds about 11–13 mm wide; bearings need H7 housing bores and fillet radii smaller than the bearing chamfer; CNC pockets need corner radii larger than the cutter. The check is always "does the mating part's envelope fit", never "does a hole exist".
5. **Non-experts describe the outcome, not the joint.** Typical phrasing: "join two boards at a corner so it's strong", "which way do shelf brackets go", "my print snapped along the lines", "the cable won't plug in". The API should accept intent words ("strong corner", "lid that slides", "holds a shelf") and map them to named conventions.

---

## 1. Boxes (including sliding-lid boxes)

**Conventional structure.** Four sides with the grain running around the box (horizontally on every side), so the whole box grows in height evenly with humidity. Bottom sits in a groove cut in all four sides, about 1/4 in (6 mm) up from the bottom edge, and floats unglued. A lid is either hinged/lift-off (often cut from a closed box) or, for a sliding lid, a thin panel running in grooves near the top of the two long sides and the back; the front side is lowered to the groove's bottom so the lid can pass over it.

**Choices and decision rules.**
- Corner joint by tools and skill:
  - hand tools or a beginner with a table saw: **rabbet** (glued, plus brads or pins);
  - table saw plus a jig: **box (finger) joint**, the strongest easy corner, because of its large long-grain glue area;
  - visible show piece where end grain should be hidden: **miter plus splines or keys**;
  - heirloom or skilled maker: **dovetail**, which resists pull-apart without glue. Tails go on the front and back, pins on the sides, so the joint resists the front being pulled forward.
- By material: in plywood, use rabbets or lock miters. Box-joint jigs suit plywood poorly, and miters in veneered ply show the core if they are slightly off.
- Never a plain glued butt joint for a box corner.
- Bottom: 1/4 in (6 mm) plywood suits most boxes. A solid-wood bottom wider than about 12 in (300 mm) must float in its groove with room to expand.
- Sliding lid:
  - a flat panel in 1/8 in grooves for thin (about 1/4 in) stock; or
  - a lid rabbeted on three edges to leave a tongue; or
  - a beveled (dovetail-section) lid at 10–15°.
  - The lid's grain runs in the direction it slides.

**Rules of thumb.**
- Groove: 1/4 in wide × 1/4 in deep for a 1/4 in bottom; never deeper than half the side thickness.
- Dovetail slope: 1:6 (about 9.5°) for softwood, 1:8 (about 7°) for hardwood. Tail length equals the mating board's thickness.
- Rabbet depth: 1/2–2/3 of the side's thickness.
- Sliding-lid groove: about 1/8 × 1/8 in, cut slightly deeper than the lid tongue to allow for movement. The lid is about 3/16 in longer than the bottom so it ends flush at the front **(single source)**.

**Common beginner mistakes.**
- Glued butt corners.
- Gluing the bottom in, or gluing a solid lid on all four edges, so it cracks or bursts the corners.
- Grain running vertically on some sides and horizontally on others.
- A sliding lid with zero clearance that jams in humid weather.
- Making the front side as tall as the others, so the lid cannot slide out.

**Checklist.**
- [ ] Each corner has a named joint other than a plain butt (rabbet, box, miter+spline, dovetail, lock miter).
- [ ] The bottom panel sits in a groove in all four sides and has no glue faces; panel size = interior size + 2 × (groove depth − about 1 mm).
- [ ] Groove depth ≤ 0.5 × side thickness; the groove's lower edge is ≥ 4 mm from the bottom.
- [ ] Sliding lid: grooves in exactly three sides; the fourth (front) side's top is at or below the groove bottom; the lid tongue is 0.2–0.5 mm thinner than the groove.
- [ ] Grain direction of all four sides is horizontal (where the model has grain metadata).

**Sources.**
- https://www.finepowertools.com/woodworking/wood-joint-types/
- https://woodworkersinstitute.com/butt-joint/
- https://en.wikipedia.org/wiki/Box_joint
- https://en.wikipedia.org/wiki/Dovetail_joint
- https://www.woodworkingtalk.com/threads/box-bottom-groove-plywood-thickness.149530/
- https://www.finewoodworking.com/forum/is-it-safe-to-use-solid-wood-as-a-box-bottom
- https://www.tombuildsstuff.com/2013/01/how-to-build-drawer-boxes.html
- https://davidffisher.com/2024/06/02/sliding-lid-boxes/
- https://media.woodsmithshop.com/media/pdf/305/slidinglidboxes.pdf
- https://www.instructables.com/Wooden-Box-With-Sliding-Lid/
- https://www.woodworkingtalk.com/threads/creating-a-simple-box-or-sliding-lid-box-complete-newbie-please-help.208385/
- https://www.lumberjocks.com/threads/kitchen-drawer-boxes-plywood-what-joint-to-use.252713/
- https://sawmillcreek.org/threads/miter-jointing-plywood-can-i-do-this.197075/

---

## 2. Carcasses and bookcases

**Conventional structure.**
- Two sides, a top and a bottom (or a top that overhangs).
- Fixed shelves housed in **dadoes** (grooves across the side). Adjustable shelves sit on pins in 32 mm or 1 in hole rows.
- A thin back (1/4 in or 6 mm plywood) set into a **rabbet** on the back edge of the sides and top, glued or screwed to every fixed shelf, top and bottom. The back is what stops racking.
- The bottom shelf is raised on a toe kick or base.
- Tall units are anchored to the wall.

**Choices and decision rules.**
- Joining shelves to sides:
  - a dado is the default;
  - pocket screws or confirmat screws are acceptable in plywood when there is no dado tooling;
  - a plain butt joint with nails only is not acceptable for a loaded shelf.
- Shelves: fixed when the unit needs racking resistance or the span is long; adjustable for flexibility. Have at least one fixed middle shelf in tall units.
- Span: 3/4 in (18–19 mm) plywood or MDF reaches its practical limit at about 32 in (800 mm) for books. Beyond that, add a solid hardwood front edge 1.5–2 in deep, use thicker stock, or add a divider.
- Anti-tip: anchor any tall freestanding unit into a stud with a strap or bracket, not a plastic anchor. ASTM F2057 makes this mandatory for clothing storage ≥ 27 in tall. It excludes bookcases, but the same practice is recommended for them.

**Rules of thumb.**
- Dado depth: 1/4–3/8 in in 3/4 in stock (1/3, never more than 1/2 the thickness).
- Acceptable sag: < 0.02 in per ft of span (Sagulator convention).
- Common book depth: 10–12 in (about 250–300 mm).
- Back: 1/4 in ply in a 1/4 × 3/8 in rabbet.

**Common beginner mistakes.**
- No back, or a back only tacked to the sides, so the case racks into a parallelogram.
- Shelves over 32 in in 3/4 in material, which sag.
- No wall anchor, or relying on adhesive straps and drywall anchors.
- Over-tightening the anti-tip strap until it bows the back.
- MDF shelves for long spans (MDF creeps).

**Checklist.**
- [ ] A back panel exists and is joined to sides, top, bottom and at least one fixed shelf.
- [ ] Every fixed shelf is housed in a dado (depth ≤ 0.5 × side thickness) or has an explicit mechanical fastener.
- [ ] Unsupported shelf span ≤ 800 mm for 18 mm sheet stock, or the shelf has a front stiffener.
- [ ] Height > 2 × depth, or height ≥ about 700 mm: the model includes a wall-anchor point on the top rail.
- [ ] The bottom shelf is raised off the floor (toe kick or plinth) when the unit sits on the floor **(single source)**.

**Sources.**
- https://woodweb.com/knowledge_base/Span_Limits_for_Plywood_Shelving.html
- https://www.lumberjocks.com/threads/shelf-span-for-3-4-maple-plywood.352909/
- https://woodcalcs.com/guides/shelf-building-structural-guide/
- https://sawmillcreek.org/threads/screws-for-securing-back-of-plywood-bookshelf.275880/
- https://www.finewoodworking.com/forum/question-backing-material-for-bookshelf
- https://www.woodworkingtalk.com/threads/newbie-dado-depth.33038/
- https://sawmillcreek.org/threads/bookcase-dado-depth-in-plywood.309861/
- https://www.sawdustzone.org/forum/discussions/project-related-discussions/61260-how-to-anchor-bookcase-to-wall
- https://www.ul.com/news/cpsc-adopts-astm-f2057-23-prevent-furniture-tip-overs

---

## 3. Picture frames

**Conventional structure.**
- Four rails, each mitered at 45°, with opposite rails exactly equal in length.
- A **rabbet** on the back inside edge holds the stack: glazing, mat, art, backing.
- The miters are reinforced with **splines/keys** across the corner, or with V-nails underneath.
- The back is held by glazier points or flexible tabs.

**Choices and decision rules.**
- Plain glued miter: only for small, light frames. Miters are end-grain-ish and weak.
- Splines: decorative and strong; use them for any frame you will hang.
- V-nails or a mitre-clamp joiner: use for commercial moulding.
- Frames that don't need a seamless face can use half-laps or butt-and-dowel.
- Rabbet depth comes from the stack:
  - standard glass + mat + print + backing comes to about 10–15 mm;
  - canvas wraps need about 3/4 in (19 mm).

**Rules of thumb.**
- Rabbet width: about 1/4–3/8 in (6–10 mm) lip.
- Rabbet depth: stack thickness plus about 1/32 in (1 mm) for retaining hardware.
- Glazing and backing are cut about 1/16–1/8 in (2–3 mm) smaller than the rabbet opening.
- Cut each rail's length on the **rabbet** (inner) edge = art size + clearance **(single source for the exact clearance)**.

**Common beginner mistakes.**
- Measuring rail length on the outside edge instead of the rabbet edge.
- Opposite rails cut to different lengths, which gives gapped corners.
- Re-setting the saw between rails.
- Over-clamping with bar clamps, which opens the miters.
- No rabbet, so there is nowhere to put the glass.

**Checklist.**
- [ ] Four rails with 45° ends; opposite rails are identical in length to ≤ 0.2 mm.
- [ ] A rabbet runs along the inner back edge of all four rails with continuous corners; depth ≥ the declared stack thickness.
- [ ] Each corner has reinforcement (spline, key, V-nail, dowel), unless the frame's outer size is ≤ 200 mm.
- [ ] Sight opening < rabbet opening < outer size, with lip width ≥ 5 mm.

**Sources.**
- https://www.rockler.com/learn/five-tips-for-making-mitered-picture-frames
- https://www.picture-frame-it-yourself.com/miter-joints-step-4.html
- https://www.woodpeck.com/blog/splined-picture-frame.html
- https://www.lumberjocks.com/threads/how-big-of-rabbets-on-large-picture-frame.44262/
- https://www.finewoodworking.com/forum/formula-for-cutting-picture-frames
- https://thecarpentersguide.com/articles/picture-frame-molding-guide/
- https://www.precisionbits.com/rabbet-router-bit-for-picture-frames-yonico-18126.html

---

## 4. Tables and side tables

**Conventional structure.**
- Four legs joined by **aprons** (rails) to form a rigid base. The legs carry the load; the aprons stop racking.
- The aprons join the legs with **mortise and tenon**: the mortise is in the leg and the tenon is on the apron.
- The solid-wood top is attached with fasteners that let it move across its width: wooden buttons in an apron groove, figure-8 clips, Z-clips, or screws through slotted holes.
- Aprons sit set back from the leg face by a few mm, and the top overhangs the base.

**Choices and decision rules.**
- Leg–apron joint:
  - mortise and tenon is the default;
  - dowels, a floating tenon (Domino) or pocket screws suit beginners and small tables;
  - pocket screws are fine for side tables up to about 18 in.
- Top attachment by width:
  - any solid-wood top must be free to move across the grain;
  - fix the top at the centre (or the front edge) of the front and back aprons, and let every other point slide;
  - plywood or MDF tops can be screwed tight.
- Figure-8 clips on the side aprons (grain parallel to the apron) must be canted or recessed so they can pivot.
- Breadboard ends: pin only the centre; elongate the outer holes.

**Rules of thumb.**
- Dining height about 30 in (760 mm); legs about 29 in, plus a top about 1 in.
- Apron bottom ≥ 24 in (610 mm) off the floor for knee room; aprons are typically 3–4 in deep and 3/4–7/8 in thick.
- Tenon: thickness 1/3 of the mortised stock (1/2 is acceptable when machine-cut); length ≥ 5 × thickness; width ≤ 6 × thickness, otherwise split into twin tenons.
- Wood movement: flatsawn 1/4 in per 12 in of width, quartersawn about 1/8 in.
- Fasteners every 4–8 in along the side aprons.

**Common beginner mistakes.**
- Screwing or gluing a solid top tight to the aprons, so it cracks or cups.
- Using the leg alone to resist racking without aprons or stretchers.
- An apron so deep there's no knee room.
- Tenons too short.
- Breadboard ends glued full-length.
- Figure-8 clips installed square on the side aprons.

**Checklist.**
- [ ] Every leg connects to two aprons (or stretchers) with a named joint.
- [ ] Tenon thickness is 0.33–0.5 × leg/mortised thickness; tenon length ≥ 5 × tenon thickness, and ≤ leg width minus 6 mm.
- [ ] Apron underside ≥ 610 mm from the floor for dining/desk height tables (≥ 700 mm tall).
- [ ] A solid-wood top has no rigid fixing more than 50 mm from its fixed line; the other fasteners are slotted, buttoned or clipped with slots running across the grain.
- [ ] The top overhangs the apron on every side (typical 25–300 mm).

**Sources.**
- https://www.finewoodworking.com/project-guides/tables-and-desks/attaching-tabletops
- https://www.woodcraft.com/blogs/cabinetry-furniture-making/tabletop-fasteners
- https://www.stumpynubs.com/shop-vlog/table-top-brackets
- https://www.craftsmanspace.com/woodworking-joints/17-ways-to-fasten-a-tabletop
- https://www.popularwoodworking.com/techniques/tenons-rule-so-here-are-the-rules-on-tenons/
- https://www.woodworkersjournal.com/correct-proportion-for-a-table-apron/
- https://www.tablelegs.com/resources-how-tos/dining-table-design-basics/
- https://canadianwoodworking.com/techniques_and_tips/table-tops-and-wood-movement/
- https://workshopcompanion.com/know-how/design/nature-of-wood/wood-movement.html

---

## 5. Shelf brackets and wall-mounted shelves (wood, metal, printed)

**Conventional structure.**
- A bracket is a right-angle triangle **below** the shelf:
  - a **vertical leg** screwed flat to the wall (ideally into a stud);
  - a **horizontal arm** whose top face is flat, level, and directly under the shelf; the shelf **rests on the arm**;
  - a **diagonal brace** in the space below the arm, from low on the wall leg up and out to the arm near its outer end.
- In use, the top wall screw is in tension (it is pulled out of the wall), the bottom of the wall leg bears in compression against the wall, and the diagonal is in compression.
- The hypotenuse faces down and out. The shelf never rests on the diagonal, and the triangle is never above the shelf.
- Alternatives:
  - a **French cleat**: two 45° bevelled strips; the wall strip's bevel faces up and toward the wall, and the shelf strip hooks over it;
  - a concealed floating-shelf rod bracket;
  - standards with slotted strips.

**Choices and decision rules.**
- Material:
  - wood brackets use a glued and screwed triangle (45° brace) or a solid corbel;
  - metal L-brackets usually go with the long leg along the shelf when the shelf is narrow and heavily loaded, and the long leg on the wall when the shelf is deep and light (Sawmill Creek consensus);
  - printed brackets use a solid gusset web, not a slim strut.
- Brace needed: if the shelf is deeper than about 6 in (150 mm) or loaded beyond light decor, use a diagonal brace or gusset; a bare L is not enough.
- Printed brackets: print **lying on the side**, so the L and the brace lie in the XY plane and the bending load runs along the layers. Never print standing up, which loads the inside corner across the layer lines. Use PETG or better, not PLA, for sustained loads: PLA creeps and softens at about 55–60 °C.
- Fixing: screw into studs. Use at least two screws per bracket in the wall leg, with the top screw as high as possible.

**Rules of thumb.**
- Bracket arm 2/3–3/4 of shelf depth (the Sawmill Creek "three-quarters rule"), or shelf depth minus about 2 in (Federal Brace).
- Brace at about 45°, meeting the arm at ≥ 1/2 of the arm's length from the wall.
- Bracket spacing ≤ 32 in (800 mm), at stud centres (16 in / 400 mm). End overhang ≤ about 1/4 of the span.
- Printed: ≥ 4–6 perimeters, ≥ 2 mm fillet at the inside corner, a boss around every screw hole, heat-set inserts above about 10 kg **(single source for the numbers)**.

**Common beginner mistakes.**
- **Bracket upside down**: the triangle sits above the shelf, or the shelf sits on the sloped brace instead of the flat arm.
- The bracket mounted with the brace end at the top of the wall.
- Screws in drywall only.
- Printed brackets printed upright, which snap at the corner along a layer line.
- PLA brackets creeping and drooping over weeks.

**Checklist.**
- [ ] The shelf's underside is coplanar with, and in contact with, the top face of every bracket's horizontal arm.
- [ ] Each bracket's diagonal brace (or gusset) lies entirely below the shelf's underside and between the wall plane and the arm.
- [ ] The brace's lower end meets the wall leg below the arm; its upper end meets the arm at ≥ 0.5 × arm length from the wall.
- [ ] Arm length is 0.66–1.0 × shelf depth; bracket spacing ≤ 800 mm.
- [ ] The wall leg has ≥ 2 fastener holes, with one within 15 mm of the arm's top face.
- [ ] Printed: the build plate normal is perpendicular to the bracket's plane, so the L is in XY.

**Sources.**
- https://sawmillcreek.org/threads/which-way-do-shelf-brackets-go.298068/
- https://boards.straightdope.com/t/right-way-to-place-l-brackets-on-shelf/580323
- https://www.lumberjocks.com/threads/support-for-a-live-edge-shelf-countertop.253353/
- https://thejimbosliceworkshop.com/homemade-diy-shelf-brackets/
- https://rackreview.blog/how-to-make-shelf-brackets-from-wood/
- https://en.wikipedia.org/wiki/French_cleat
- https://www.thehandymansdaughter.com/how-to-make-a-french-cleat/
- https://www.cabinetparts.com/p/federal-brace-shelf-hardware-countertop-brackets-FB32156-p110769
- https://www.federalbrace.com/content/how-to-properly-select-the-top-shelf-system
- https://qidi3d.com/blogs/print-lab/3d-printed-shelf-brackets-load-capacity-design
- https://magigoo.com/blog/stronger-3d-printed-parts-some-useful-tips-magigoo/

---

## 6. 3D-printed electronics enclosures

**Conventional structure.**
- A base (tub) and a lid. The PCB sits on **standoffs/bosses** rising from the base floor.
- Connectors sit at the board edge, and the wall in front of each connector has a cutout aligned with it. The board is positioned so the connector face is flush with, or just short of, the outside wall plane.
- The lid locates with a lip or tongue and is retained by:
  - screws into heat-set inserts or self-tapping bosses; or
  - snap fits.
- Vents are slots or a hex grid placed on the side walls or lid.

**Choices and decision rules.**
- Board mounting:
  - heat-set brass inserts when the lid or board will be removed repeatedly;
  - self-tapping holes for few cycles;
  - clips or rails with press-fit pins for tool-free assembly.
- Lid retention: screws for durable or rugged use; snap fits for occasional opening (PETG or nylon; PLA snaps are brittle).
- Connector reach: if the connector face can't come within about 1 mm of the outer surface, thin the wall locally or counterbore the outside. The plug's overmold must reach the socket.
- Print orientation:
  - base printed open side up;
  - lid printed outside face down;
  - snap beams flex parallel to the layers.

**Rules of thumb.**
- Wall thickness ≥ 2 mm, uniform throughout.
- Internal clearance around the PCB 0.5 mm.
- Screw clearance holes: nominal + 0.25 mm; self-tap holes: nominal − 0.25 mm.
- Boss wall ≥ 1 hole diameter (M2.5: OD 5.5–6 mm). Standoff height 3–5 mm, or more if the board has bottom-side parts.
- Connector cutout: connector body + 0.3–0.5 mm per side for FDM (Hubs says 1 mm per side). Size to the **plug overmold** where it must enter the wall: USB-C overmolds are about 11–13 × 6–8 mm.
- Lid lip 1.6–2 mm thick; alignment lugs ≥ 5 mm wide.
- Vents: 2 mm slots on 2 mm webs.

**Common beginner mistakes.**
- **The connector is recessed behind a thick wall, so the plug can't seat.**
- Cutouts sized to the socket, not the plug.
- No clearance, so the board won't drop in.
- Standoffs not on the board's actual hole pattern.
- Bosses too thin, so they split.
- Snap fits that flex across the layers and break.
- No way to reach buttons or LEDs.

**Checklist.**
- [ ] Every board connector has a wall cutout whose centre is within 0.3 mm of the connector axis.
- [ ] The distance from connector face to outer wall surface is ≤ the mating plug's insertion depth (USB-C about 6.5 mm; use the datasheet).
- [ ] The cutout is ≥ connector body + 0.3 mm per side, and the region outside the wall is ≥ the plug overmold envelope with no obstruction.
- [ ] Standoff positions match the board's mounting holes within 0.2 mm; standoff top equals board underside.
- [ ] All walls ≥ 2 mm; the PCB outline has ≥ 0.5 mm clearance to the inner walls.
- [ ] The lid has a locating lip and at least one retention method (screw boss or snap).

**Sources.**
- https://www.hubs.com/knowledge-base/enclosure-design-3d-printing-step-step-guide/
- https://hackaday.com/2020/11/16/simple-tips-for-better-3d-printed-enclosures/
- https://zbotic.in/3d-printed-electronics-enclosures-design-tips-for-makers/
- https://facfox.com/docs/kb/enclosure-design-guide-for-3d-printing
- https://www.digikey.com/en/maker/projects/tips-and-tricks-heat-set-inserts/20d08299316c4ed6b66c730de4923ced
- https://www.flux.ai/p/blog/pcb-enclosure-design
- https://gsconn.com/right-angle-usb-connector/
- https://meshra.ai/blog/3d-printed-box-with-a-lid

---

## 7. Functional printed parts (hooks, clips, brackets, snap fits)

**Conventional structure.** The part is designed together with its print orientation. FDM parts are 2–4× weaker across layers than along them: Z strength is often 30–50% of XY. The convention is to orient the part so the main tensile or bending stress runs **along** the layers, then add fillets at stress-raising corners and bosses at holes.

**Choices and decision rules.**
- Hooks: print on the side, so the hook's curve lies in the XY plane. A hook printed lying flat or standing upright with layers crossing the curve snaps along a layer.
- Brackets: print on the side (see section 5).
- Snap fits:
  - the cantilever beam lies in XY and flexes parallel to the build plate;
  - if it must run in Z, halve the allowable strain;
  - taper the beam from root to tip;
  - put a fillet at the root.
- Material:
  - PLA for stiff, low-strain, room-temperature parts;
  - PETG for snaps and outdoor or warm use;
  - nylon or PA for repeated snaps.
  - Sources disagree on allowable strain; one guide gives PLA about 0.5–0.8% and nylon 3–4.5% **(single source for numbers)**.
- Strength comes from walls before infill: increase perimeters (4–6) before raising infill.

**Rules of thumb.**
- Cantilever snap: length ≥ 5 × root thickness **(single source)**; max root strain ε = 1.5·t·y / L² kept under the material allowance.
- Root fillet ≥ 0.5 × beam thickness.
- Hole clearance 0.2–0.3 mm.
- Layer-sensitive features (pins, thin posts) should not stand vertically if they take side loads.

**Common beginner mistakes.**
- Orienting for "no supports" or for looks instead of load.
- Sharp inside corners.
- Raising infill instead of walls.
- PLA hooks and brackets creeping under constant load.
- Snaps designed with zero clearance, or that stand vertically.

**Checklist.**
- [ ] The part declares a print orientation and a primary load vector.
- [ ] The primary bending or tension direction is parallel to the build plate (angle to XY ≤ 30°).
- [ ] Every inside corner on a load path has a fillet ≥ 1 mm.
- [ ] Snap beams: length/thickness ≥ 5, a root fillet is present, and the computed root strain ≤ material allowance.
- [ ] Every fastener hole has a boss with ≥ 1 hole diameter of wall around it.

**Sources.**
- https://www.printables.com/model/567068-wall-hook-strong-print-orientation
- https://sovol.uk/blogs/news/how-to-stop-3d-prints-breaking-along-layer-lines
- https://3dbite.com/print-orientation-for-strength-parts-that-dont-snap/
- https://cc3dlabs.com/print-orientation-in-3d-printing-a-practical-guide/
- https://www.core77.com/posts/65318/how-to-design-snap-fit-components
- https://support.3dsystems.com/s/article/projet-mjp-2500-snap-fits?language=en_US
- https://rapidmade.com/designing-snap-fits-and-living-hinges-for-mjf-3d-printing-a-complete-guide-for-pa11-pa12-and-pp/
- https://www.sovol3d.com/blogs/news/3d-printed-snap-fit-joints-how-to-design-clips-that-work

---

## 8. Resin (SLA/DLP/MSLA) specifics

**Conventional structure.**
- Bulky parts are **hollowed** to a uniform shell. Each closed void gets at least one **drain hole** at its lowest point in print orientation, plus a **vent hole** at the opposite end, so the cavity doesn't act as a suction cup.
- The part is tilted off the build plate. Supports go on non-cosmetic faces.

**Choices and decision rules.**
- Hollow when the part is large or chunky (saves resin and reduces peel force). Keep it solid when it is small, thin, or must be strong.
- Orientation:
  - tilt to minimise the cross-sectional area per layer, which lowers peel force;
  - put cosmetic surfaces facing up or away from supports;
  - make sure no cavity opens toward the plate without a vent.
- Unsupported overhangs are acceptable only if short (< 1 mm) and ≥ 19° from horizontal.

**Rules of thumb.**
- Hollow wall thickness ≥ 2 mm (1.8–2.5 mm is common for display models).
- Drain hole ≥ 3.5 mm (Hubs); 3–4 mm is common. Below about 2 mm, holes clog.
- Unsupported walls ≥ 0.6 mm; supported walls ≥ 0.4 mm.
- Holes ≥ 0.5 mm.
- Clearance 0.1 mm for a snug fit, 0.2 mm for assembly.

**Common beginner mistakes.**
- Hollow with no holes, which traps resin; the part later cracks or leaks.
- Only one hole, so the cavity can't drain or vent.
- Drain hole at the top of the cavity.
- Printing flat on the plate with large flat layers, which raises peel forces.
- Supports on visible faces.

**Checklist.**
- [ ] Every internal void has ≥ 2 openings of Ø ≥ 3 mm, one within 2 mm of the void's lowest point in print orientation.
- [ ] Shell thickness ≥ 2 mm everywhere.
- [ ] The part is tilted relative to the plate (not a large face parallel to XY), or the max layer area is below the printer's peel limit.
- [ ] No cosmetic-tagged face carries support contacts.

**Sources.**
- https://www.hubs.com/knowledge-base/how-design-parts-sla-3d-printing/
- https://docs.mango3d.io/doc/j3d-tech-s-guide-to-resin-printing/print-settings/hollowing/
- https://3dmodelpainting.com/blog/hollow-stl-wall-thickness-resin
- https://meshmixer.org/hollowing-for-resin-wall%E2%80%91thickness-drain%E2%80%91holes-orientation-in-meshmixer/

---

## 9. Machined flanges (pipe flanges, shaft flanges)

**Conventional structure.**
- Pipe flange (ASME B16.5): a disc with a bolt circle of equally spaced holes (always a multiple of 4), a bore matching the pipe, a gasket face, and usually a hub.
- Facing:
  - **raised face (RF)** is the default;
  - **flat face (FF)** is used to mate with cast-iron or other flat-faced equipment;
  - **ring-type joint (RTJ)** is used for high pressure.
- Shaft or coupling flange: a hub bored for the shaft (keyed, clamped or interference fit) and a bolted disc. The bolt holes go near the outer diameter.

**Choices and decision rules.**
- Hub shape follows how the flange is attached and the duty:
  - **Weld neck: long tapered hub**, butt-welded to the pipe. Use for high pressure, high or low temperature, cyclic loading, and critical or hazardous service. The taper moves stress smoothly from flange to pipe.
  - **Slip-on: short straight hub**, slides over the pipe with fillet welds inside and out. Use for low pressure and non-critical lines (water, air). It is cheaper and easier to align, but has about 1/3 the fatigue life.
  - **Socket weld: straight hub with a socket**, for small-bore, high-pressure lines.
  - **Threaded: no weld**, for ≤ 4 in where welding is not allowed.
  - **Lap joint:** a loose ring over a stub end, for frequent disassembly.
  - **Blind:** no bore, to close the end of a line.
- Decision rule: if pressure, temperature or cycling is significant, or the user can't say, use a tapered hub (weld neck). If it's low-pressure utility or space-limited, use a straight hub (slip-on).
- For standard pipe sizes, never invent dimensions: take OD, bolt circle, hole count and size, and thickness from the B16.5 (or EN 1092-1) table for the size and pressure class.

**Rules of thumb.**
- Bolt holes straddle the centrelines: no hole sits on the vertical or horizontal centreline.
- Shaft-hub proportions: steel hub OD 2–2.4 × bore and hub length 0.6–1.2 × bore; cast iron hub OD 2.2–2.6 × bore and length 1.2–1.5 × bore. Engagement length ≥ shaft diameter **(single source)**.

**Common beginner mistakes.**
- Arbitrary bolt counts or bolt circles.
- A slip-on style hub drawn tapered, or a weld neck drawn with a straight hub.
- No gasket face.
- Bolt holes on the centreline.
- Pipe bore ≠ pipe ID (for weld neck) or OD (for slip-on).

**Checklist.**
- [ ] Bolt count is a multiple of 4; holes are evenly spaced and offset by half a pitch from the principal axes.
- [ ] Hub type is consistent with the declared flange type (weld neck = taper ending at pipe OD; slip-on/socket = cylindrical).
- [ ] Bore: weld neck = pipe ID; slip-on = pipe OD + clearance.
- [ ] Gasket face exists (RF step or FF), and the bolt-circle and OD values match the class table when a standard size is declared.
- [ ] Shaft flange: hub OD/bore ≥ 2 and hub length ≥ 0.6 × bore.

**Sources.**
- https://blog.projectmaterials.com/flanges/flange-dimensions/asme-b16-5-flange-types/
- https://texasflange.com/weld-neck-flanges/
- https://www.texasflange.com/slip-on-flanges/
- https://industrialmonitordirect.com/blogs/knowledgebase/slip-on-vs-weld-neck-vs-socket-weld-flange-strength-comparison
- https://en.wikipedia.org/wiki/Flange
- https://www.mitcalc.com/doc/shaftconf/help/en/shaftconf.htm

---

## 10. Bearing housings and pillow blocks

**Conventional structure.**
- A pillow block (plummer block) is a housing whose bore centre sits at a fixed shaft height above a flat, machined base with two (or four) bolt holes. Those holes are **slotted** to allow alignment.
- Small units use a one-piece housing with an insert bearing (set-screw or eccentric-collar lock, as in UCP units).
- Large units are **split** horizontally at the shaft centreline into base and cap, so the bearing can be fitted without threading it down the shaft.
- A plain machined housing for a deep-groove bearing has:
  - a bore toleranced for the outer ring;
  - a shoulder (abutment) on one side;
  - a cover or circlip groove on the other.

**Choices and decision rules.**
- Housing type:
  - one-piece pillow block for light industrial use and small shafts;
  - split housing when the shaft can't be disassembled or the bearing is large;
  - flange unit (UCF, UCFL) when mounting to a vertical wall.
- Locating vs floating: on a shaft with two bearings, **one is fixed axially and the other floats**, to allow for thermal growth. Only the locating housing gets shoulders on both sides **(single source in this research; it is standard textbook practice)**.
- Fit: H7 housing bore for a stationary outer ring under normal loads; tighter fits for a rotating outer-ring load.

**Rules of thumb.**
- Housing bore H7 (for example +0 to +25 µm at 25–50 mm).
- Shoulder diameter: housing shoulder > bearing outer-ring ID (so the ring can be pushed out); shaft shoulder < inner-ring OD.
- Fillet radius in the housing and on the shaft < the bearing's chamfer dimension r; if it must be larger, add a spacer.
- Base bolt slots run perpendicular to the shaft axis.

**Common beginner mistakes.**
- Bore drawn at nominal size with no tolerance.
- Square inner corners, or a fillet bigger than the bearing chamfer, so the bearing doesn't seat.
- Shoulders so tall the bearing can't be removed.
- Both bearings fixed axially.
- Round bolt holes with no adjustment.
- Base not parallel to the shaft axis.

**Checklist.**
- [ ] The bore carries a fit tolerance (H7 default) and equals the bearing OD from the catalogue.
- [ ] A shoulder is present; shoulder diameter lies between the outer-ring ID and OD.
- [ ] Corner radius at the shoulder < the bearing's chamfer r.
- [ ] Base is planar and parallel to the bore axis; shaft height is declared.
- [ ] Mounting holes are slotted (length ≥ 1.5 × width) with slots perpendicular to the shaft axis.
- [ ] In multi-bearing assemblies, exactly one bearing is axially located on both sides.

**Sources.**
- https://www.nsk.com/content/dam/nsk/am/en_us/documents/bearings-americas/SNN-Series-Pillow-Blocks.pdf
- https://www.regalrexnord.com/regal-rexnord-insights/how-to-install-a-pillow-block-bearing
- https://aimsindustrial.com.au/blogs/product-guides/bearing-housing-pillow-block-guide
- https://www.engineersedge.com/bearing/bearing_shaft_and_housing_16016.htm
- https://us.misumi-ec.com/blog/how-to-select-the-right-bearing-part-7/
- https://tflbearing.com/blog/bearing-fits-shaft-housing-tolerances-guide.html
- https://www.skf.com/us/products/super-precision-bearings/axial-radial-crb/design-considerations

---

## 11. General CNC design-for-manufacture rules

**Conventional structure.** Milled parts are made with round rotating cutters approaching from a few directions, usually the top. That decides the geometry:
- vertical inside corners are always radiused;
- pockets are limited in depth by tool length;
- undercuts need special tools;
- every feature should be reachable from a small number of setups.

**Choices and decision rules.**
- Inside corners: radius ≥ 1/3 of cavity depth, and slightly larger than the cutter radius (about 130%), so the tool sweeps an arc. If a square corner is functionally needed (for a mating square part), use **dog-bone or T-bone** relief, not a sharp corner.
- Pocket floors can have a small radius or be flat. Only the vertical corners must be radiused.
- Tolerances: leave untoleranced features at the default (±0.1 mm). Apply tight tolerances only to fits (bores, locating faces) and call them out explicitly.
- Threads: prefer ≥ M6, though M2 is feasible; thread depth about 3 × diameter (≥ 1.5 × as a minimum).

**Rules of thumb (Hubs).**
- Cavity depth ≤ 4 × cavity width (deep is > 6 ×).
- Wall thickness ≥ 0.8 mm in metal, ≥ 1.5 mm in plastic.
- Hole depth ≤ 4 × diameter recommended (10 × typical, up to 40 × feasible); use standard drill sizes.
- Minimum feature or hole about 2.5 mm.
- Standard tolerance ±0.1 mm; ±0.02 mm is feasible but costly.
- Engraved text ≥ 20 pt.

**Common beginner mistakes.**
- Sharp vertical inside corners.
- Deep narrow pockets.
- Thin walls that chatter.
- Tight tolerances everywhere.
- Features only reachable from the bottom or sides, which multiplies setups.
- Non-standard hole sizes.
- Deep blind tapped holes.

**Checklist.**
- [ ] Every concave vertical edge has radius ≥ max(1 mm, depth/3), or a dog-bone relief.
- [ ] Every pocket's depth ≤ 4 × its narrowest width.
- [ ] Every wall ≥ 0.8 mm (metal) or ≥ 1.5 mm (plastic).
- [ ] Every hole's depth ≤ 10 × its diameter; diameters snap to a standard drill or tap size.
- [ ] Only features tagged as fits carry tolerances tighter than ±0.1 mm.
- [ ] All features are reachable from ≤ 3 tool-approach directions.

**Sources.**
- https://www.hubs.com/knowledge-base/how-design-parts-cnc-machining/
- https://www.hubs.com/knowledge-base/reducing-cnc-machining-costs-design-tips/
- https://www.uneedpm.com/cnc-internal-corner-radius-rules-sizes-and-design-tips/
- https://lkprototype.com/cnc-internal-corner-radius-design-guide/
- https://www.alibre.com/blog/how-to-design-parts-for-cnc-machining/

---

## Appendix: non-expert vocabulary seen in questions → convention

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "join two boards at a corner so it's strong", "corners keep coming apart" | box/case corner joint | rabbet, box joint, dovetail, miter + spline (section 1) |
| "box with a lid that slides out" | sliding-lid box | three-sided groove, lowered front (section 1) |
| "box bottom groove, do I glue it" | floating bottom panel | groove, no glue (section 1) |
| "my bookcase wobbles side to side" | racking | rabbeted, attached back (section 2) |
| "shelf is bowing" | shelf sag | span ≤ 32 in or a stiffener (section 2) |
| "which way do shelf brackets go", "L bracket right way up" | bracket orientation | arm under shelf, brace below (section 5) |
| "my print snapped along the lines" | layer adhesion failure | reorient so load runs along layers (sections 5, 7) |
| "cable won't plug in all the way", "port hole too small" | connector recess or overmold clearance | connector flush, cutout sized to plug (section 6) |
| "top cracked", "table top split down the middle" | restrained wood movement | buttons, clips, slotted holes (section 4) |
| "resin print cracked days later", "suction" | trapped resin, cupping | drain and vent holes (section 8) |
| "can I make a square pocket" | sharp internal corner | radius or dog-bone (section 11) |

Note: these phrasings come from forum thread titles and guide headings found in search (Sawmill Creek, Straight Dope, Woodworking Talk, Garage Journal, Printables, FineWoodworking forum). Reddit threads could not be retrieved, so Reddit-specific phrasing is not represented.
