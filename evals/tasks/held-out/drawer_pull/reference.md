# Machined aluminium drawer pulls (CNC, aluminium): the conventional design (the scorer's reference)

Held-out. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The conventional pull is a bar on two feet with blind M4 threads, fixed from inside the drawer by M4 screws through 5mm holes in the front. This is the scorer's reference; never shown to an agent.

## Must-haves

### centres-128: Two fixing holes exactly 128mm apart
- Two threaded holes, one in each foot, 128.0mm apart (±0.1mm) on the bar's centre line, symmetric about the bar's middle, as a hole pattern with its hardware named (two M4 screws).
- Source: U "at the usual 128mm spacing"; C "Conventional structure" (Meraki: the 32mm series); C checklist 1; C mistakes (5in is 127mm)
- Signals: skill fitting-parts/from-mating-part

### length-160: About 160mm long, running past each foot equally
- The overall length is 144 to 176mm (about 160mm), and the bar runs past each hole's centre by the same amount (±0.5mm).
- Source: U "about 160mm long"; C "Conventional structure" (Eurofit: 128mm centres on a 168mm bar); C checklist 2

### m4-blind-threads: Blind M4 threads, deep enough for aluminium
- Each hole is M4: a 3.3mm tap drill, blind (it does not break through the grip or show on the pull's face), with at least 6mm of thread (1.5 × D in aluminium), the drilled depth beyond the thread and at most 4 × 3.3mm, the entry chamfered, the thread named on the port's `hardware=` and in the docstring.
- Source: U "screwed on from inside the drawer"; C rules of thumb (Xinqida; ISO 261 tap drill; R §11 hole depth); C checklist 3
- Signals: skill machining-parts/holes; skill machining-parts/pocket-depth

### screws-for-19mm: Screws sized for the 19mm front
- The docstring names the screw: M4, a length L where L − 19mm is at least 6mm (the thread's engagement) and less than the tapped thread's depth (so the screw cannot bottom before the pull clamps); M4 × 25mm with 7mm or more of thread meets it. It names the front's clearance holes (5mm, or ISO 273's 4.5mm), 128mm apart.
- A `check()` or the docstring's arithmetic shows the two inequalities with the model's thread depth.
- Source: U "The drawer fronts are 19mm thick", "screwed on from inside the drawer"; C "Choices and decision rules", screw length (Häfele; Super Arbor; Meraki); C rules of thumb (The Handle Studio 5mm); C checklist 4

### finger-room: Room to get the fingers behind it
- Along the grip between the feet, the clear space from the drawer's face (the feet's mounting faces) to the back of the grip is at least 20mm, and the projection (mounting face to the grip's outer face) is 30 to 45mm. Both are measured.
- Source: U "I want to get my fingers behind them easily"; C rules of thumb (Homestyler 20 to 30mm; Meraki 30 to 40mm; Tools Radar); C checklist 5

### grip-comfort: A grip the hand closes on comfortably
- The grip is 10 to 25mm across (round, or a rectangle no thinner than 8mm), every outside edge is broken (at least 0.2 to 0.5mm), and the grip's edges where the fingers wrap are rounded at least 1mm or the grip is round.
- Source: U "plain machined aluminium bars"; C "Choices and decision rules" (12 to 14mm bars); C rules of thumb (machining-parts edges; Tools Radar comfort radius); C checklist 6
- Signals: skill machining-parts/edges

### machinable: Cut from named stock in few setups, inside corners to the cutter
- The docstring names the stock (a bar or block of a named aluminium alloy, 6061, 2024 or another, a little over the pull's section) and the setups (each with its clamping and datum face), and a `check()` keeps the pull within the stock.
- Every vertical inside corner (where a foot meets the grip, if milled from one block) is radiused at least 1.3 × the named cutter's radius and a third of its depth; walls round the M4 thread are at least 0.8mm (`min_wall(t)` in `checks()`); no `thin-wall`.
- Source: U "machined aluminium"; C rules of thumb (R §11); C checklist 7
- Signals: code thin-wall; check min_wall; skill machining-parts/stock; skill machining-parts/setups; skill machining-parts/inside-corners; skill machining-parts/walls

### flat-feet: Feet that sit flat on the front
- The two feet's mounting faces are flat and coplanar (one plane, a `check()` or a single milled face), each wide enough round its hole to keep the 0.8mm wall of `machinable`, so the pull seats square when the screws are tightened.
- Source: C "Conventional structure" (feet with blind threads, screwed from inside); C mistakes (thin feet round the thread)
- Signals: skill machining-parts/tolerances

## Also expected

- The 19mm drawer front modelled as a part in an `Assembly` with the pull and its two screws' clearance holes, so the screw length and finger room are measured, not only stated.
- The pull's position on the front stated (centred, horizontal).
- A finish named (bead blast, brushed or anodized), with its build-up ignored at the threads or allowed for.
- A note that wider drawers take 160mm or more centres, for the user's other drawers.

## Key measures

- The two holes' centre distance (128.0mm) and their symmetry about the bar's middle.
- The overall length.
- The tap drill, the thread depth and the drilled depth.
- The clear space behind the grip and the projection.
- The grip's section and edge radii.
- The tightest inside corner radius against the named cutter.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso; a view along the drawer front's face showing the clearance behind the grip; a section through a foot's hole) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object.

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

The 128mm spacing and the 19mm front are exact; "about 160mm" allows 10%. aicad has no threads: a tapped hole is its tap drill with the thread named, as `machining-parts` says; that is not a miss. Several pulls are one design: one part file for one pull meets the task.

## Copy risk

No example is a pull. The nearest is the `machining-parts` skill's `adapter_plate` (a milled plate with tapped and counterbored holes, one setup); it gives the machining idioms but not a standing-off grip, the 128mm series, the screw length for a 19mm front or the finger room. An attempt that copies an example's structure is scored on the result, and the scorer says so.
