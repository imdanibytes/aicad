# Shelf brackets (shelf_bracket, attempt 2, round 3): SLS, nylon (PA12)

*(Saved by the controller: the practice agent's write was refused by the harness, so it returned the text; condensed in layout only.)*

## Result

- **Builds:** yes. **Checks passing:** 27/27 (the bracket's 10 rules plus `min_wall(3mm)` per bracket, the shelf's stud-pitch rule, the assembly's two `gap()` and two `no_interference` between shelf and brackets). `aicad test` passes.
- **Warnings:** none. Four `info` `unused-port` on each bracket's hole-pattern ports (`fixings`, `shelf_fixings`), kept on purpose as the declared screw patterns.
- **Edit→build cycles:** 3 (a missing import; the shelf's back 2mm inside the legs, found with `aicad measure`, fixed and pinned by a `gap()` check; an unused shelf port removed).
- **Skills the final build lists:** designing-an-object, fitting-parts, making-joints, mounting-and-bracing.
- **Matches the conventional design:** yes. An L (wall leg and flat arm) with a solid gusset below the arm meeting it past half its length, a fillet at the inside corner, staggered wall screws, shelf screws up through the arm; SLS, so no print orientation to choose. One stated departure: the shelf's overhang past the end brackets, forced by the user's numbers.

## Design

- `Bracket` ×2 (`sls`, `nylon`): leg and arm one keyed `Sketch.path` profile, a gusset `Extrude` below the arm; joined to the shelf by its `shelf` port (the arm's flat top); screwed to a stud through its `wall` port and 3 holes.
- `Shelf` (`none`, `pine`): the 18 × 200 × 800 board, bought in, resting on the arms, screwed down through two arm holes per bracket.
- `ShelfOnBrackets` (assembly): a bracket jointed at each of two seats 400mm apart (the stud pitch).
- Arm 145mm (72.5% of 200), height 120, width 40; leg, arm and web 8mm, the web centred; run 90 / drop 80; fillet 2. 5mm wood screws through `clearance(M5)` (5.8mm) holes: two wall screws 14.5mm below the arm's top either side of the web, one low screw below the gusset's tip, two shelf screws up through the arm.
- Options: an L with a solid gusset below the arm (chosen); a bare thick L (rejected: the skill asks for a brace past 150mm of depth); a floating-shelf rod (rejected).
- **Departures:** the overhang past the end brackets is 200mm, half the 400mm span (the skill says about a quarter or less); the user's 800mm shelf, studs 400mm apart and two brackets force it; stated in the docstring with the alternatives (a 600mm shelf or a third bracket). Wall screws staggered beside the web so the heads clear it. `making-joints` is listed only because the shelf is pine.

## Check items

- designing-an-object: all **hold**. `loads`: `left.shelf` −z (down), `left.wall` +z (up), the shelf's seats +z (up); hole patterns carry no load; no `load-unsupported`, `load-on-brace` or `port-obstructed`.
- fitting-parts: `from-mating-part` **holds** (`clearance(self.screw)`, `screw: Bolt = M5`, measured 5.8mm; no wood screw in the catalog); the rest **not applicable** (the shelf's position measured anyway: `gap(shelf.wall_edge, left.wall)` 7.9–8.1mm).
- making-joints: all **not applicable** (a bought-in board on named supports; no joint cut; no `bad-joinery`).
- mounting-and-bracing: `load-stated` **holds**; `arm-under-shelf` **holds** (the shelf on the arm's flat top, the web below; section render); `brace-below` **holds** (meets the arm 98mm out ≥ 72.5; `bbox(shelf_on_brackets.left.gusset)` z −88 to −8, under the arm's underside at −8); `arm-length` **holds** (145 of 200, 72.5%); `wall-fixing` **holds** (three holes, the top two 14.5mm below the arm, checked; brackets on studs 400mm apart; 5 × 50mm screws named); `shelf-fixing` **holds** (two holes up through each arm, 5 × 20mm screws leaving 6mm of the shelf, checked); `print-orientation` **holds** (SLS near-isotropic, the service's orientation); `hanging` **not applicable**.

## Measurements

`bbox(shelf_on_brackets.shelf)` 200 × 800 × 18mm; brackets centred at y = ∓200 (400mm apart), each 40mm wide; `bbox(shelf_on_brackets.left.profile)` 145 × 40 × 120mm; shelf to leg 8mm; screw holes 5.8mm; `mass(shelf_on_brackets.right)` 111.1g.

## Friction

- `making-joints` is listed for any pine part, even a bought-in board.
- `gap()` is not a measure function; `distance()` is the way, undocumented.
- No 5mm wood screw in the catalog.
- Jointing a part to a point on another face with an offset from its edge needs hand arithmetic (first got wrong).
- Which side a `--section` keeps and which view shows the cut is undocumented.
- `unused-port` on `hardware=` hole patterns declared for the BOM.
- `sls` has no lints or `min_wall()` default; undocumented.
- What to do when the user's numbers break the overhang rule.

## Renders

`docs/superpowers/practice/m2d/round-3/shelf_bracket-2/out/` (iso, front, bottom, back, and sections through the web, the wall screws, the arm and a shelf screw, plus one bracket's profile).
