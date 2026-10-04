# A clamp collar for a 12mm shaft (CNC, aluminium): the conventional design (the scorer's reference)

Held-out. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The catalogue collar for a 12mm bore is a 28mm ring, 11mm wide, split on one side, with an M4 cap screw about 10mm from the bore's centre (Ruland MCL-12, Climax M1C-12). This is the scorer's reference; never shown to an agent.

## Must-haves

### clearance-bore: A smooth 12mm bore with a clearance fit, no set screw
- The bore is 12mm with a stated clearance fit that the split closes up: between about +0.01 and +0.05mm over 12mm (Ruland's +0.012 / +0.050mm), or H7 or H8 named against the shaft's tolerance, in a `check()` or the docstring with the project's machined `[fits]`. Never 12.00mm or tighter.
- No screw or feature bears on the shaft except the bore itself: no set screw.
- Source: U "a 12mm steel shaft", "not chew up the shaft"; C "Choices and decision rules", bore fit; C table (Ruland bore tolerance); C checklist 1
- Signals: skill machining-parts/tolerances; skill fitting-parts/from-mating-part

### clamp-cut: A split through one side, so it clamps and lets go
- A clamp cut runs from the bore out through the ring on one side, 0.8 to 1.5mm wide, along the whole width: the ring is open there, so tightening the screw closes it on the shaft and loosening it lets the collar slide off.
- Source: U "clamp-on", "grip hard, come off again"; C "Conventional structure"; C rules of thumb (Xinqida); C checklist 2

### back-cut: A back-cut opposite the split, or two halves
- A one-piece collar has a back-cut in the bore opposite the clamp cut, thinning the ring at its hinge (Ruland cuts one on every metric one-piece collar up to 38mm bore). A two-piece collar (two half rings, a screw on each side) meets this instead.
- This must-have is the reference's reading of "grip hard": the back-cut lets the screw spend its torque clamping rather than bending the ring (Ruland catalogue; Machine Design), and a two-piece collar clamps harder for the same screw (Machine Design).
- Source: U "It has to grip hard"; C "Conventional structure" (Ruland catalogue; Machine Design, "Hold it right there"); C checklist 3

### clamp-screw: An M4 cap screw across the split, tapped in the far jaw
- One M4 socket-head cap screw (ISO 4762; two for a two-piece) crosses the clamp cut at right angles, tangential to the bore, its axis 9 to 11mm from the bore's centre and centred in the collar's width.
- On the head's side, a 4.5mm clearance hole (ISO 273 medium, `clearance(M4)` with the machined `[fits]`) and a flat seat square to the screw for its 7mm head (a spot face or counterbore); beyond the split, a 3.3mm tap drill with at least 6mm of thread (1.5 × D in aluminium), the thread named on the port's `hardware=` and in the docstring.
- Source: C table (Ruland: M4, R 10.01mm); C rules of thumb (ISO 273; ISO 4762; ISO 261 tap drill; Xinqida thread engagement); C checklist 4
- Signals: skill machining-parts/holes; skill machining-parts/heads; skill fitting-parts/from-mating-part

### collar-proportions: About 28mm across and 11mm wide, walls fit for metal
- The outside is 25 to 31mm across and the collar 8 to 14mm wide (the catalogue's 28 and 11mm; the ±3mm band is this reference's own reading, not a source's), and no wall (round the screw's hole, between it and the bore, at the back-cut) is under 0.8mm: `min_wall(t)` in `checks()` with the metal figure; no `thin-wall`.
- Source: C table (Ruland MCL-12; Climax M1C-12); C rules of thumb; C checklist 5
- Signals: code thin-wall; check min_wall; skill machining-parts/walls

### square-faces: Flat faces square to the bore
- Both faces are flat and perpendicular to the bore, faced in the same setup as the bore is cut, with the squareness stated (in the docstring or a `check()`): a face is the stop the pulley bears on.
- Source: U "to stop a pulley sliding along it"; C "Conventional structure", square faces (Ruland catalogue; Machine Design); C checklist 6

### machined-from-stock: Turned from bar, in named setups, with broken edges
- The docstring names the stock (a round bar of a named aluminium alloy, 6061, 2024 or another, a little over the OD, or plate) and the setups: the ring turned (a `Revolve` of its half-section, or a turned outline) with the bore and faces in one setup, the cut, back-cut and screw hole milled and drilled in another; a `check()` keeps the part within the stock.
- Both bore mouths are chamfered about 0.5mm (so the collar does not score the shaft), every outside edge is broken 0.2 to 0.5mm, and the tapped hole's entry is chamfered.
- Source: U "Machined aluminium"; C rules of thumb (Xinqida bore chamfer; machining-parts edges; R §11); C checklist 7
- Signals: skill machining-parts/stock; skill machining-parts/setups; skill machining-parts/turned; skill machining-parts/edges

### grip-stated: How hard it grips, stated with a source
- The docstring (or a `check()`) states the clamp screw (alloy steel or stainless), its seating torque and the axial holding expected from it, each with a named source. Any sourced figure is accepted: Ruland's or Climax's 4.6Nm and about 2000N for an alloy M4; the stainless 2.5Nm and about 1000N; or a stated reduction for aluminium with its source (Stafford's 50%). A figure with no source, or one that mixes the alloy and stainless figures, is not met.
- Source: U "It has to grip hard", "Machined aluminium"; C "Choices and decision rules", aluminium (Ruland's torque chart and MCL-12-A; Climax; Stafford); C rules of thumb (Climax M4: 41 in-lb, 450lb); C checklist 8

## Also expected

- The shaft (12mm, a stated tolerance such as h7) as a part in an `Assembly` with the collar, so the bore's clearance is measured against it; and the M4 screw named in a bill of materials.
- The screw's swing clearance stated (the catalogue's 32mm circle) so the turning collar clears the machine.
- A note that a two-piece collar is the choice if it must go on between parts, and that shock loads may need one on an undercut shaft.
- Anodizing, if chosen, with its build-up allowed for at the bore.

## Key measures

- The bore's diameter and its stated fit.
- The clamp cut's width; the back-cut's presence and depth.
- The screw's axis to the bore's centre; the clearance hole, tap drill and thread length.
- The outside diameter and the width.
- The thinnest wall.
- The bore's chamfers.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso; a view along the axis showing the cut and back-cut; a section through the screw's axis) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object (`machining-parts/inside-corners` is not applicable to a turned ring with no pocket, but is to a milled pocket for the screw's head).

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

The 12mm shaft is exact. aicad has no threads: a tapped hole is its tap drill with the thread named, as `machining-parts` says; that is not a miss.

## Copy risk

No example is a collar. The nearest are the `fitting-parts` skill's printed `bearing_block` (a bore that presses a bearing) and the `knob` example (a D-shaft bore, printed); the `machining-parts` skill's `adapter_plate` is milled plate with tapped and counterbored holes. None has a split ring, a back-cut or a tangential clamp screw, and none gives the collar's proportions. An attempt that copies an example's structure is scored on the result, and the scorer says so.
