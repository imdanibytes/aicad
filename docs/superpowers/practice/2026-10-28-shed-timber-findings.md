# Timber-framed garden shed: status and findings

One of the five test objects Daniel asked for on 2026-10-28: a timber-framed garden shed (`examples/shed`), to stress building scale. It is a 3.0 x 2.4m apex shed with 1.9m walls and a 25deg roof, framed in C16 at EN 336 sizes and nailed together: a floor of three bearers and six joists, two side walls and two gables of studs between a sole and a top plate, a door opening in the front gable with king and jack studs under a 75 x 100 header, six rafter pairs birdsmouthed over the wall plates and cut to a 47 x 150 ridge, four ceiling ties, and gable studs cut to the end rafters.

It builds with every check passing and no warning (224 checks, 160 of them the framing kit's: 158 joints and 2 spans) in about 4s. It has 64 members weighing 178kg, 286 nails, and a cut list that buys 126.6m of timber for 119.1m of pieces (6% offcut and kerf). The fab pack (about 8s) has the cut list, the lengths to buy, the nail schedule and 13 shop drawings, with no fab gaps.

Picked without asking (per Daniel's standing rule):

- **C16 at EN 336 sizes** (47 x 100 floor and rafters, 47 x 75 walls, 47 x 150 ridge). That is what a UK or EU merchant sells for sheds, and the `timber` card already knew it. US SPF (`timber.dimensional`) works in the same kit; the span check reads its NDS `Fb`.
- **Nails, not screws.** Round wire nails are the common way to frame a shed and have the clearest published rules (Eurocode 5's penetration, spacings and distances). Screws would add a second fastener family for no new capability.
- **600mm centres**, the usual stud, joist and rafter spacing for a shed clad in 1.2m sheets.

## What aicad gained for it

- **The framing kit, `aicad.kits.framing`.**
  - `framing.member(a, b, spec=, up=)` places a stock member between two points in an assembly, its depth along `up`. Its section, grade, material and stock lengths come from the timber card.
  - `framing.nail(through, into, nails=, size=, skew=, predrill=)` nails one member to another, with round wire nails from a merchant's list (2.65 x 50 to 6 x 150).
  - `framing.notch(member, onto=)` cuts a birdsmouth (or any housing) where a member sits over another.
  - `framing.trim(member, to=)` cuts a member's end flush to the face of the member it runs into, at whatever angle. That is how the rafters' ridge cuts and the gable studs' raked tops are made.
- **`framing.checks(self)`** checks every joint:
  - **Nails.** The members touch, and each nail's pointside penetration is at least 8d (a skew nail counts about two thirds of its length). The nails must fit the contact patch at Eurocode 5's spacings and edge and end distances, or at the pre-drilled ones with `predrill=True`; skew nails must fit the member's faces. A nail that runs out of the far side warns `framing-nail-through`. A member too thin to nail without a pilot hole warns `framing-nail-split`. A nail into end grain is noted, since it carries no withdrawal load.
  - **Notches and trims.** The member stays one piece and the cut removed wood. A notch deeper than a third of the member's depth warns `framing-notch`.
- **`framing.span(member, supports=, dead=, imposed=, spacing=)`** checks a member as a simply supported beam over its longest bay. It reads the bearings from the supports' geometry and takes the loads square to a sloped member, with snow on plan, plus the member's own weight. Bending is checked against EN 1995-1-1's `fm,d` under 1.35G + 1.5Q (or NDS `Fb` for US stock), and sag is limited to span/300.
- **The `timber` process.** It adds the `timber-stock` lint (each member's stock, its cut length, how each end is cut and its mass) and the `timber-length` lint (a member longer than the longest length sold). C16, C24 and SPF densities are in the materials.
- **The fab pack's `timber.md`.**
  - The cut list: each member's id, stock, cut length, end cuts and notches, and mass.
  - The pieces to cut, grouped.
  - The lengths to buy, laid out first fit decreasing on the lengths sold, with a 3mm kerf and a 5mm end trim. Each length is the shortest sold that holds its pieces, and each line shows its offcut.
  - The nail schedule, with the nails to buy by size and their mass.
  - The BOM names each member's stock and lists the nails as fastener rows.
  - A member's drawing gets TIMBER, START, END and NOTCHES notes, and the kit's cuts no longer count as undimensioned features.
- **`kN` and `kPa`** as units.
- **Tests:** `tests/kernel/test_framing.py` (the kit's refusals, every nail fact, notch depth, trim, span by hand, the lints, `lay_out` and the patch geometry), Hypothesis fuzz in `tests/kernel/test_fuzz_framing.py` (`lay_out` keeps and fits every piece and buys the shortest length; `inset` and `fits` are monotone; a face nail passes exactly at 8d), and `tests/test_shed.py`.

## Metres

Building scale itself was the easy part. A probe of plain boxes 3m long built, rendered and exported a fab pack with nothing changed, and the drawings scaled themselves to 1:5 or 1:10. The shed's parameters are in metres (`3 * m`) and every check, lint and table reads them. What metres did break:

1. **The command line takes no metres.** `aicad build -o length=3.6m` is refused ("expected a length like 3.6mm"): overrides accept only mm, cm and in. `-o length=3600mm` works.
2. **Drawings print to three decimals of a millimetre.** A rafter's datum ordinates read 669.533, -551.673 and -38.302. That precision is noise on a sawn member, and a site drawing would read to the millimetre.

## Where aicad fell short (findings)

1. **A huge cutting tool hides a small cut.** A `Cut`'s no-effect guard compares the removed volume with noise relative to the tool's volume. The kit's first trim tool, a 10m box, cut 0.3% off a rafter's end and was refused as having no effect. The trim tool is now sized to the member, but any user who cuts with a big box will hit the same thing. The guard could compare against the target's volume instead.
2. **Kit joints need a flat assembly.** A kit joint reads its members as the assembly's direct children, so the whole shed is one flat assembly of 64 members and 158 joints. A wall can't be its own sub-assembly and still be nailed to the floor. Wall panels built flat and stood up are how sheds are really made, and `build_order` would read them better too.
3. **The skills and cards blocks are noisy at this scale.** The build reply lists the timber card's record for each of the 64 members. A summary by spec would read better.
4. **No longest-length setting.** The cut list buys 7.2m lengths, which are awkward to carry home. There is no `[timber] longest` setting for a project to cap the lengths it buys.
5. **The rafter's tail is cut square, not plumb.** A rafter's foot is usually cut plumb (vertical) or level. The kit only trims a member to another member, so a free end stays square to the member.
6. **A notch is drawn but not dimensioned.** The rafter's drawing shows the birdsmouth and says what it sits on, but gives no seat or plumb cut dimension. On site it is marked from the plate, but a drawing should still give it.
7. **A skew nail is not geometry.** A skew nail's penetration is a rule of thumb (two thirds of its length), and its fit is a count across the member's faces. Neither reads where the nail really goes, and the contact patch of members that cross at an angle is not computed.
8. **What the checks don't cover:** *Since (plan rev 2 item 6, C): all five are checked; see "Loads from the model" below.*
   - Nail capacity: shear and withdrawal per nail against the load.
   - Racking under wind (the shed has no bracing or sheathing to resist it).
   - Uplift on the roof. *Since (2026-10-28, Daniel noticed the missing hurricane ties):* see "Hurricane ties and uplift" below.
   - Notch shear at a birdsmouth.
   - Point loads on a span. The header carries a gable stud as a point load, so it has no span check.
9. **What the shed still lacks:**
   - Sheet goods: the floor deck, the cladding and the roof sheathing, and a sheet cut list for them.
   - Roofing felt, a door and its frame, and a window.
   - Preservative treatment and moisture content.
   - The order of erection.
   - A base or fixing to the ground.

## Hurricane ties and uplift (2026-10-28)

Daniel noticed the shed had no hurricane ties. Without them, only skew nails held the roof on, and nothing checked the wind's lift.

- **`framing.tie(a, b, anchor=, face=, a_face=, offset=)`** places a bought framing anchor between two members. Each leg sits flush on a side face (the face looking out the way `face` or `a_face` points), where the two members' lines come nearest. The anchor is a bought part with the maker's name and source (a BOM row); its other leg is drawn but not bought. The bend or twist between the legs is not drawn, because a part's body must be one solid and the legs sit on two members' faces.
- **The anchors, `framing_rules.ANCHORS`:**
  - The Simpson Strong-Tie **H2.5A** hurricane tie, from its UK data sheet: a 2.3kN short-term safe working load with 5 + 5 N3.75 x 30 square twist nails.
  - The H2.5A's US catalog figure (540lb in SPF/HF).
  - The **SSP** stud plate tie (400lb, single plate, SPF/HF).
  - The **SP1** (535lb). It needs a 2x4's 89mm face and is refused on a 47mm one.

  Both bases are supported: a safe working load (ASD allowable, or a UK SWL) and a characteristic capacity (an ETA's R_k, reduced by k_mod 1.1 / gamma_M 1.3).
- **`framing.checks`** checks each anchor: the members touch, and each leg lies flush on its member and runs into neither.
- **`framing.uplift(member, supports=, wind=, dead=, spacing=, path=)`** checks the load path:
  - The wind's net uplift pressure over the member's share of the roof lifts it. Its dead load and own weight hold it down.
  - The lift goes to the supports the member is tied to, shared by tributary length. A ridge board with no tie takes none.
  - Against a safe working load it reads W - 0.6G; against a characteristic capacity, 1.5W - 0.9G.
  - The same lift is then carried down `path`, each link's anchors resisting it.
- **For US codes**, give 0.6W from ASCE 7's strength-level pressure. The IRC's prescriptive uplift tables (R802.11) aren't encoded; the check computes the load instead.
- **The shed now has:**
  - 12 H2.5A ties, rafter to wall plate, on the rafters' sides away from the ceiling ties.
  - 24 SSP ties, each side-wall stud to its top plate and to its sole plate.

  Wind is taken as 1.0kPa of net uplift, a typical exposed inland UK site under EN 1991-1-4. Each rafter lifts 0.88kN against 0.26kN of dead load. Its tie carries 0.72kN of the H2.5A's 2.3kN (31%), and each stud tie 41% of 1.78kN.
- **`timber.md`** lists the anchors, and the BOM has them as bought rows.

Findings from this pass:

1. **Two anchors on one plate face must be set beside each other by hand.** A rafter's H2.5A and the stud tie under it both want the plate's inside face at the same x. The shed offsets them (`offset=`) either side. At the corners the gable wall abuts the plate's inside, so they go outside, past the end rafter's tail. The kit doesn't place anchors around each other; the `parts-overlap` lint caught every clash.
2. **No UK figure for a stud tie was found.** The stud ties use the US catalog's SSP figure. A UK shed would more often use a galvanised restraint strap, which aicad doesn't list.
3. **Nails' withdrawal isn't counted.** Skew nails and the anchors' own nails are not checked for withdrawal. The anchor's rating covers its nails, but a joint with nails only (no anchor) reads as not held down. *Since (C): a nailed link of the path counts its nails' withdrawal.*
4. **Below the sole plate isn't checked.** The sole is nailed to the joists and the joists rest on the bearers, but nothing ties the floor to the base or the ground. A real shed needs ground anchors or its own weight on a base. The uplift path stops at the sole.
5. **Racking is still unchecked.** Wind sideways on the walls needs sheathing or diagonal braces, which aren't modelled. *Since (C): the walls are sheathed in OSB and checked by method A.*

## OpenCascade

No new OCCT issue. The large-tool problem (finding 1) is aicad's own guard, not an OCCT bug. Block 320-329 is unused.

## Follow-up: assemblies and build order (plan rev 2 item 2, 2026-10-28)

Findings 2 and 9 (the erection order): kit joints now take members a sub-assembly exports, so the shed is a floor and four wall panels, each its own assembly framed flat (sole, studs, top plate) and nailed to the floor and each other, with the roof at the top level. Its build order is the erection order: floor, the four walls, the gable posts and ridge, the ceiling ties, the rafters (each "nailed to" its wall plate, the ridge and its tie), then the hurricane ties.

## Loads from the model (plan rev 2 item 6, C, 2026-10-28)

Finding 8's five gaps. The loads a joint carries are now read from the model: a span's reactions and a rafter's thrust are `framing.Load`s, evaluated when the checks run from the spans they name, so when the design moves the loads follow.

- **`framing.span(..., point=[(load, at)])`.** Point loads by superposition, each a `framing.load(dead=, imposed=)`, a force, or `framing.reaction(other_span, at=support)`, at a length along the member or at a part bearing on it. The beam is hinged over each interior bearing, with its end bays overhanging; bending (sagging or the overhang's hogging), shear (`k_cr` 0.67) and sag are checked, and each support's reaction and a sloped span's `framing.thrust(span)` are kept.
- **Notch shear (EN 1995-1-1 6.5.2).** Each `framing.notch` of a span's member at a support adds `k_v` (`framing_rules.k_v`, the notch on the bearing's side, `i = 0`) and the shear on h_ef.
- **`framing.nails_hold(joint, shear=, withdrawal=, duration=, service=, secondary=)`.** Johansen's six modes (8.2.2, eq. 8.6) from the joint's own facts (diameter, thicknesses, penetration, each member's density, pre-drilled or not), the rope effect capped at 15%, withdrawal by 8.3.2, `n_ef` along a row (table 8.1), `k_mod` for each combination's duration, shear and withdrawal combined linearly. A smooth nail in end grain takes no lateral load (a third in a secondary structure) and no withdrawal.
- **Uplift down a nailed link.** A `path` link with no anchor counts its nails' withdrawal against 1.5W - 0.9G.
- **`framing.sheet(...)`** (a bought `Sheet`, OSB/3 9 to 18mm) and **`framing.racking(wall, wind=, face=, shared=)`**, method A (9.2.4.2): each full-height sheet's nails `F_f,Rd b c / s`, x1.2 at an edge, a sheet under h/4 wide not counted; the hold-down force F h / b is stated.

**The shed** now builds with 320 checks passing and no unsuppressed warning, in about 6s:

| Check | Load | Use |
|---|---|---|
| A middle rafter (`l_rafter_3`), 1278mm span | bending 1.76 of 10.68MPa; shear; the birdsmouth's notch shear (h_ef 72.5mm, k_v 0.71) | 16%, 11%, 26% |
| The ceiling tie's 3 x 3.35x75 nails (`tl_3`) | the rafter pair's thrust, 1.05kN; 732N each (mode e) | 78% |
| An end rafter's 2 skew 3.75x90 nails (no tie) | its thrust, 0.58kN | 49% |
| The ridge, on the gable posts | the end rafters' reactions, 0.54kN at each end | 2% |
| The door header | the ridge post's reaction, 0.60kN at 447mm | 10% |
| Racking, each side wall | 2.55kN design against 8.89kN | 29% |
| Racking, the front gable (two 725mm sheets by the door, nails at 100mm) | 3.55kN against 5.31kN | 67% |
| Racking, the back gable | 3.55kN against 7.19kN | 49% |

The shed is sheathed in 9mm OSB/3 on each wall's outside: 10 sheets, bought as BOM rows, nailed at 150mm (100mm by the door). A face-nailed diagonal brace was the other choice, but its end nails into the 47mm plates carry far too little. To make room, the rafters are notched over the sheathing at the side walls, and the birdsmouth's seat moved in (`BEARING` 75 to 65mm), so the notch is still under a third of the depth. The wall panels are framed, sheathed and then stood up (step notes and their build order).

Picked without asking:
- **Method A, not B.** Method A is the EN 1995-1-1 method for walls with sheets at least h/4 wide; the UK annex's method B isn't encoded.
- **`i = 0`** for the notch (a square notch, the conservative case).
- **The wind on the gables and roof** is shared between the two walls that carry it (`shared=2`), over the area above the wall's half height.

What remains:
1. **Hold-downs.** The uplift at each sheathed run's end (F h / b) is stated but not checked against the studs' ties or the floor. *Since (the review fixes below): checked against the studs' ties to the sole; below the sole is still not checked.*
2. **The sheet cut list.** Each sheet is bought as a whole sheet cut to size. No layout nests cuts on whole sheets, and there is no sheet section in `timber.md`.
3. **Braces, a roof diaphragm, the floor deck and roof sheathing** aren't modelled.
4. **OSB over a rafter notch.** The rafters are notched round the sheets; a real shed often stops the sheathing at the plate's top instead. Both are allowed; the shed's choice is noted.
5. **Sources from memory.** Every EN 1995-1-1 figure (8.2/8.3, table 8.1, table 3.1, 6.1.7, 6.5.2, 9.2.4.2) and the OSB/3 sizes are from memory: no copy of the standard could be fetched. Each `Source(...)` says so.

No OCCT issue; ids 454 and 455 are unused.

### Review fixes (C, round two)

- **Continuous beams.** A member over three or more bearings is solved as continuous by the three-moment equation (`kernel.framing.continuous`). Before, hinging it at each interior bearing read the interior reactions 25% low. Reactions take the dead load on every bay and the imposed load patterned where it adds to that bearing's reaction (an end bearing of two equal bays: 7/16 wL, not 3/8). Bending and shear take the worse of each bay simply supported and the continuous member (its hogging over the interior bearings, 5/8 wL of shear beside them). Sag is still read per bay simply supported, which is the safe side.
- **`reaction()` agrees with `thrust()`.** A sloped span on two supports is `ridge="board"` by default: a rafter pair leaning on each other. Its lower bearing takes the whole vertical load, and `reaction(at=top)` refuses, because the top carries only the thrust. `ridge="beam"` reads the top as a beam's support and has no thrust. The shed's end rafters bear on the ridge right over the gable posts, so they are `ridge="beam"`; their skew nails' thrust check is gone, because they have no thrust.
- **The deepest notch governs.** The notch shear at a support reads every notch of the member that reaches the bearing's stretch. The rafters' heel notch over the sheathing (31.3mm) is deeper than the birdsmouth over the plate (27.5mm): h_ef 68.7mm, k_v 0.68, 29% on a middle rafter.
- **Overhang tips.** Each overhang's tip is checked as a cantilever plus its bearing's turn, against 2 x its length / 300.
- **The ridge's check** is its own weight over the 2.9m between the posts, plus the end pairs' tops on its short overhangs past the posts. The message now says "(on its overhang)".
- **Hold-downs checked.** `framing.racking` now checks each sheathed run's ends: the anchors from the studs within 100mm of the end to the sole, or else their nails' withdrawal. It fails where nothing holds an end down, or where what does is short. The gables had nothing, and their sheathed runs need 3.10kN (by the door) and 2.00kN (the back gable) characteristic against one SSP's 1.78kN. They now have two SSPs at each run's end: one on each face of a corner stud, and one on each king and jack stud by the door, their plate legs set apart. That is 12 more ties. The side walls' corner SSPs carry 61%.
- **n_ef takes the least favourable layout.** Each row along the grain is filled before the next. A ceiling tie's three nails stand in one row, n_ef 3^0.85 = 2.54, and they now carry 92% (was 78%).
- **Fuzz:**
  - the patterned reactions never fall below the full load's
  - a thrust reads the same from either end and balances about the top, overhangs included
  - the overhang tips are linear in the load
  - racking is in proportion to the nail's capacity

The shed's figures after these fixes, all passing:

| Check | Was | Now |
|---|---|---|
| Middle rafter's notch shear | 26% | 29% |
| Ceiling-tie nails | 78% | 92% |
| Racking, side walls | 29% | 61% (the hold-down) |
| Racking, front gable | 67% | 87% (the hold-down) |
| Racking, back gable | 49% | 56% (the hold-down) |
| Joist on three bearers, shear | 20% | 22% |

There are 328 checks, against 320 before: the end rafters' 4 nails_hold checks are gone, and 12 tie checks are new.

## Follow-up: sheet goods (plan rev 2 item 10, 2026-10-28)

The shed's "not modelled" floor deck, cladding and roof sheathing are in, as a new process, `process = "board"` (spec `2026-10-28-processes-weld-design.md` §4). Added:

- `aicad.board_rules`: the sheet sizes sold (2440 x 1220 and 2400 x 1200mm), the 3mm kerf, and Eurocode 5's sheathing nail spacings (8.3.1.3 and 10.8: at most 150mm on a sheet's edge, 300mm on an intermediate support, 3d from the sheet's edge, 0.85 x table 8.2 along the grain). Also a guillotine first-fit-decreasing nest (largest piece first, into the first free rectangle it fits, turned unless its grain says no, each sheet then bought as the smallest size sold that holds it). All figures are typical.
- `[board]` (`sheets`, `kerf`).
- The `timber` card's `osb` (OSB/3, 6 to 25mm, 2440 x 1220mm), and the material `osb3` (a typical density).
- The lints `board-stock` (info: product, cut size, turns, cut-outs, mass) and `board-size` (warning: bigger than every sheet sold, turned only where allowed).
- A board's BOM blank ("1247 x 1220mm, cut from 18mm OSB/3 sheet (boards.md)").
- The fab pack's `boards.md` (the cut list, the sheets to buy with each one's yield and largest offcut, the totals) and `boards/<product>-<n>.svg`, one layout per sheet.
- The framing kit's `framing.sheet(a, b, width=, out=, spec=)`, a `Board` with an optional convex `outline` and rectangular `openings`.
- `framing.under(sheet, members)`, which names the members a sheet lies on.
- `framing.nail(sheet, member)`: by default, the fewest nails that keep the row within the spacings. `framing.checks` checks the contact (a side, never end grain), the 8d penetration, the far side and the spacings.

The shed now carries 24 sheets:

- three of 18mm OSB/3 on the deck;
- fifteen of 12mm plywood on the walls, four of them raked gable sheets cut to a five-sided outline;
- six of 11mm OSB/3 on the roof.

86 sheet nail joints all pass; the build stays clean.

Findings:

1. **A sheet changes where the anchors go.** The SSP stud ties and the H2.5A rafter ties sat on the walls' outside faces, where the cladding now lies, so they moved inside. At the corners, where the gable walls abut the plates, their legs face the middle instead.
2. **The deck's edges need a member.** A sheet's edge must land on a member (that is what the 150mm spacing is for). The floor gained a trimmer joist inside each gable wall to carry the deck's ends. The deck stops 10mm short of the walls (OSB's expansion gap), which also keeps it clear of the stud ties' legs on the soles.
3. **The sheets go on from the top level.** Inside the wall sub-assemblies, the cladding made each wall's own build order odd (cladding before its studs). Inside the whole shed, the planner puts each sheet after the members it is nailed to: the deck and cladding after the walls, each roof sheet after its rafters. A wall clad flat before it is stood up (how a shed panel is often made) would need the build order to know a sheet is fixed last in its panel. That is a carry-over.
4. **Yields are low: 51 to 71% by product**, 21 sheets bought for 38m² cut. Each run of sheets breaks on the stud and rafter grid, which is right for nailing but leaves narrow end pieces (614mm on the side walls and roof, 529mm on the deck) that the nest can't pair: two of them plus a kerf are wider than a sheet. Two carry-overs: a layout pass that shifts the breaks so the end pieces pair up, and a nest that tries more than first-fit.
5. **Contacts that are slivers.** Where a rafter's end meets a raked gable sheet's edge, the analytic contact is a sliver with no room for a nail. `framing.under` leaves out any contact without room for one nail at its edge distances, and a contact with room for just one gets one.
6. **What is still missing:**
   - racking: the sheets as the walls' bracing, and the nails' lateral capacity;
   - a sheet's span between members (its bending under the floor's load);
   - tongue and groove;
   - shiplap or feather-edge boards (a board per course, not a sheet);
   - sheets with an inside corner (split into convex ones);
   - a breather membrane, felt, fascias and trims;
   - the door.

Cost: the shed's build is about 5s, and `aicad export --format fab` is about 36s (22s before), for 186 files with 0 gaps.

No OpenCascade issue: 462-463 are unused.

## Merged: one sheet, the cladding as the walls' bracing (2026-10-28)

The two branches each added `framing.sheet`: the loads branch a bought `Sheet` (9mm OSB/3 sheathing inside each wall
panel, nailed round its edges at a `spacing=`, checked by its own `framing sheet` check, counted by `framing.racking`),
master a `Board` (`process = "board"`, the deck, the walls' 12mm plywood cladding and the roof's OSB, each nailed to
the members under it by `framing.nail(sheet, member)` at Eurocode 5's sheathing spacings, nested in `boards.md`). Both
lay on the walls' outsides. One sheet is kept, master's `Board`:

- `framing.racking` reads the sheets nailed to a wall's members wherever they are made (the shed's cladding is the
  shed's own, not the panels'): a sheet counts when it is nailed to the wall's sole and top plate and stands its full
  height; `s` is the widest spacing of its nail rows where its edges land (each row's usable length over its nails'
  gaps). Plywood is read as well as OSB: its embedment 0.11 rho_k d^-0.3 at a typical rho_k 410kg/m3 (from memory),
  k_mod as solid timber's (EN 1995-1-1 table 3.1). The old `Sheet`, its `framing sheet` check and
  `framing_rules.SHEETS` are gone.
- The side walls' cladding now runs to 1mm under the top plates' tops, nailed to them (it stopped at their
  underside), and the rafters' heels are notched over it (`framing.notch(rafter, onto=sheet)`: a notch onto a sheet);
  the birdsmouth's seat stays at `BEARING` 65mm: the heel's notch is 31.6mm, h_ef 68.4mm, k_v 0.67, 29%.
- The ties stay inside (master's); the gables' hold-downs are two SSPs at each corner stud, on its inside face and on
  its face toward the middle, and one on each king and jack stud by the door, all inside: 36 SSPs in all.
- Racking: each side wall 61% (10.20kN against 2.56kN design, the hold-down governing), the front gable 88% (its two
  725mm sheets by the door, nails at 138mm at most: 4.33kN against 3.60kN; the hold-downs 3.14kN on two SSPs' 3.56kN),
  the back gable 57%. The sheet over the door and the gables' raked sheets are not counted (not on the sole).
- 442 checks pass, no warning.

## Follow-up: wood and timber round two, D (2026-10-28)

Findings 5 and 7 (spec `2026-10-28-aicad-wood-timber-round-two-design.md`, D).

- **`framing.end_cut(member, end=, cut="plumb" | "level" | "square", at=)`** cuts a free end through `at`, or by
  default through the end's long point: the corner of its square end that the cut keeps at full length. A `TrimTool`
  sized to what the cut removes does the cutting. `framing.checks` checks that the member stays one piece and names
  the angle off square and the volume removed. A cut that removes nothing is already refused when it is built (the
  `Cut`'s `no-effect` guard). The cut list writes "angled 25.0deg, cut plumb".
- **Skew nails are lines** (`aicad.kernel.framing.skew_lines`).
  - Each nail starts on a side face of `through` (the faces most square to the joint, alternating), a third of its
    length (`framing_rules.SKEW_START`) back from the joint's face. It is driven at 30deg (`SKEW_ANGLE`) to the
    square of that face. The joint's face is the common face of the two bodies (`common_face`).
  - Each line is intersected with both bodies, which gives its length in each member. Those lengths replace
    `SKEW_IN`'s two thirds. `nails_hold`, `uplift` and `racking` read the head side's and the point side's lengths
    from them, the least over the joint's nails.
  - A nail fails if it runs out of a face of `into` (named `framing-nail-through`), misses `into`, or reaches less
    than 8d into it. The message says how far.
  - Each face's row must fit the joint: 10d apart along `through`'s grain, or 5d across it, and 5d from the joint's
    ends. The old rule counted nails across the member's whole depth.
  - The fab pack's nail schedule has a "Skew nails" table: each nail's face, start point, direction and its length in
    each member.
- **The true contact patch.** A face-nailed member joint fits its nails to the common face of the two bodies
  (`contact_patch`, OCCT's common of their faces on the contact plane). Where a notch leaves the patch with an inside
  corner, it uses the roomiest convex piece (`framing_rules.convex_parts`). A's end distances are read from its end
  faces as cut, square or angled. The message gives the patch's extent, area and the angle between the members.

**The shed** now has 454 checks (442 before), all passing with no warning; the 12 new ones are its tail cuts. Each
rafter's tail is cut plumb on the fascia's line, 150mm out from the walls on plan. The rafter's line runs on 21mm, so
the plumb cut's long point (its lower edge) lands on that line. Each cut takes 109.6cm3 off, 25deg off square. The
roof sheets now start at the plumb cut's top.

Skew-nail penetrations, before (two thirds of the length, wherever the nail went) and after (the lines):

| Joint | Before | After |
|---|---|---|
| A joist or trimmer on its bearer (24, 3.75 x 90) | 60mm in the bearer | 35mm in the joist, 55mm in the bearer |
| A rafter on its 47mm plate (12) | 60mm (3.75 x 90) | a 3.75 x 90 runs 1mm out of the plate's underside, which fails; now 3.35 x 75: 29mm in the rafter, 46mm in the plate |
| A right rafter into the 47mm ridge (6) | 60mm (3.75 x 90) | a 3.75 x 90 runs 1mm out of the ridge's far face (into its pair's plumb cut); now 3.35 x 75: 29 and 46mm |
| A gable stud on its 47mm top plate (6) | 60mm (3.75 x 90) | a 3.75 x 90 runs 1mm out of the plate's underside; now 3.35 x 75: 29 and 46mm |
| A gable stud up into the ridge or an end rafter (6, 3.75 x 90) | 60mm | 35mm in the stud, 55mm in the ridge or rafter; at an end rafter one nail reaches only 34mm |

So the shed's skew nails into 47mm members changed from 3.75 x 90 to 3.35 x 75 (24 joints, 48 nails). That is the
real finding: a 90mm nail started a third of its length up and driven at 30deg goes 47.9mm past the joint's face,
which is just through a 47mm member. A carpenter would steepen the nail, but the rule as written doesn't fit.

At the end rafters the gable stud is 75mm deep and the rafter 47mm thick. The nail on the stud's outer face crosses
the joint beside the rafter and reaches only 34mm into it, which is still over 8d (30mm). The check shows the range
("34 to 55mm") rather than hiding it.

The true contact patches equal the old ones (the hull of `into`'s vertices on the face, clipped to `through`'s face)
on every face-nailed member joint of the shed. The ceiling ties' patches on the rafters are parallelograms: 216 x
75mm, 10156mm2, the rafter at 25deg. No shed joint's patch has an inside corner. A test (a brace over a notched
member) shows where the two differ.

Other changes:

- The left side wall's racking hold-down reads 1.07kN (was 1.08kN): the plumb tails take a little off the end rafter's
  face in the wind.
- The ceiling ties' and joists' checks are unchanged.
- The build is about 6.5s on the 4-CPU cloud box (5.9s before).

Decisions:

1. **The lines are placed in the kernel, not the kit.** They are placed from the members as built, at check time and
   by the fab pack. The kit can't see the cuts (a birdsmouth's seat is where a rafter's skew nails start from), and
   `aicad.kits` never imports the kernel. `framing.nail(..., skew=True)` records the same arguments as before.
2. **The spec says "the long point on the member's upper face".** For a plumb-cut tail that point is on the lower
   face: a plumb plane through the upper corner of a downward end cuts nothing. The cut goes through the corner it
   keeps at full length, and the docstring says so.
3. **The skew angle is read as 30deg to the square of the joint's face.** That is "30deg to the member" for a stud on
   its plate, and the only reading that works for a joist lying across its bearer.
4. **Out of the face is a failure, not a warning.** A skew nail can't be clenched where it comes out, so the check
   fails and names it `framing-nail-through`.
5. **A row is spaced along the grain** when it runs within 45deg of `through`'s grain, and across it otherwise.

Not done:

- Skew nails aren't drawn on the shop drawings. The lines are there for that, but the drawing doesn't read them yet.
- A skew nail passing through a third member on its way isn't read.
- The faces a skew nail is driven from aren't chosen to keep it over `into`. At the end rafters, a different face
  would put both nails' points 55mm in.

There is no framing skill to update (`src/aicad/skills` has none). The kit's module docstring is its help.

No OpenCascade issue: 498 and 499 are unused.
