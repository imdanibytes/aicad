# A printed handlebar clamp for a bike light (fdm, PETG): the conventional design (the scorer's reference)

M2e. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The conventional mount is a band round the 31.8mm bar beside the stem, in two halves screwed together (or hinged on a steel pin and closed by one screw), lined with rubber, its bore 31.8mm plus the liner with a gap left between the halves; M4 (or M5) screws into nylon-insert lock nuts in hex pockets or heat-set inserts; and a cradle or second band on top that grips the 25mm light, square to the bar and pointing forward, aimed a few degrees down by turning the band on the bar. Each printed piece prints with its clamping hoop in the layers. This is the scorer's reference; never shown to an agent.

## Must-haves

### pieces-assembly: Printed pieces as Parts, placed on a modelled bar by an Assembly
- Each printed piece (the band's halves, or the band and its hinged strap; a separate light holder if there is one) is its own `Part` with process `fdm` and material PETG, and an `Assembly` places them round a modelled 31.8mm bar (a `Part` with process "none", the bar) with the 25 × 90mm light (process "none") in its holder; `no_interference` between the printed pieces and the bar and light holds (or a `gap()` shows the liner's space).
- The docstring lists the bought-in hardware: the screws (size and length), nuts or inserts, washers, and the liner.
- Source: U "a printed clamp that holds the light on my handlebar"; C "Conventional structure"; C checklist 1
- Signals: skill designing-an-object/pieces; skill designing-an-object/intake

### fits-on-bar: Goes round the bar from the side, and fits beside the stem
- The band opens to go round the bar without coming off its ends: two halves joined by a screw on each side, or a hinge with a metal pin (a screw or a bought pin, named) and one closing screw. A closed ring, or a one-piece C that must spring open by the bar's width, does not meet this.
- The band's width along the bar is 12 to 25mm, measured on the model, so it fits on the 31.8mm section beside the stem (the docstring says where it goes: beside the stem, on the oversize section).
- Source: U "on my handlebar, the normal 31.8mm bar next to the stem"; C "Choices and decision rules", two halves or a hinge; C rules of thumb (fits on the bar); C checklist 1

### bar-bore: The bore sized from the bar and the liner, still able to tighten
- The bore is 31.8mm plus twice the stated liner thickness (within ±0.3mm, measured on the model as drawn round the bar), or 31.8mm with a stated reason for no liner; the bar's 31.8mm is given in the docstring as given, with its real range (about 31.7 to 31.9mm).
- With the band drawn closed on the bar, the clamping faces (or the hinge's closing ears) keep a gap of about 1 to 3mm, measured with `gap()` or `aicad measure`, so the screw pulls the band onto the bar and not face onto face.
- Source: U "the normal 31.8mm bar"; C "Typical sizes" (real diameter); C "Choices and decision rules", the bore; C checklist 2
- Signals: skill fitting-parts/from-mating-part; skill designing-an-object/measured

### bar-protected: A liner, rounded edges, and nothing hard on the bar
- A rubber liner (an inner-tube strip, a rubber shim, 0.6 to 2mm, named with its thickness in the docstring) sits between band and bar; a TPU liner printed as its own part also meets this.
- Every edge of the bar bore is chamfered or rounded (0.5mm or more), and no screw, nut, insert or seam touches the bar (measured or shown in a section).
- Source: U "not scratch the bar"; C "Choices and decision rules", a liner, not bare plastic (Renthal); C checklist 3

### fasteners: Machine screws into lock nuts or inserts, sized from the catalog, with wall round them
- The band closes with M4 (or M5) screws through clearance holes from `clearance()`, into nylon-insert lock nuts (ISO 7040) in hex pockets sized from the nut (about 7mm across flats for M4, plus clearance) or into heat-set inserts from `insert_hole()`, each named in the docstring; a washer under each screw head. A plain nut with thread-locker on the plastic, or a screw into a bare printed hole, does not meet this.
- At least 2mm of plastic surrounds each screw hole, nut pocket or insert (`min_wall()` passes, no `thin-wall` warning).
- Source: U "It needs to stay put on bumpy roads"; C "Choices and decision rules", screws and nuts, lock the nut mechanically (CNC Kitchen; Loctite; ISO 7040); C rules of thumb (walls); C checklist 4
- Signals: skill fitting-parts/from-mating-part; skill fitting-parts/insert-boss; skill designing-for-fdm/walls; code thin-wall

### stays-put: The road's shock load stated, and the band's grip and torque worked out against it
- The docstring (or a `check()`) states the light's mass (about 60 to 100g, assumed) and a shock factor with its source (about 15 to 20g: the conventions' 12.6g cobble and 15g handlebar peaks), works out the turning moment on the band about the bar, and shows the band's grip (from the screw's preload and the liner's friction) exceeds it; it states a tightening torque (about 1Nm for M4 in PETG, or another with its reason) and says to re-check it after the first rides (PETG relaxes).
- The bar bore carries a `load=` for the bar's reaction (or the light's seat a `load=` for the light pressing on it), with no `load-unsupported` warning.
- Source: U "It needs to stay put on bumpy roads"; C rules of thumb (shock, twisting moment, preload, grip, tightening torque); C "Choices and decision rules", printed clamps relax; C checklist 5
- Signals: skill designing-an-object/loads; skill mounting-and-bracing/load-stated; code load-unsupported

### light-held: The light gripped from its own size, unable to slide, turn or rattle
- The light's holder (a band or a cradle with a strap or screw) is sized from the 25mm light plus its liner or clearance, a param, and takes up the "about 25mm" by a closing gap, a liner or a strap; a rigid cradle drawn at exactly 25mm with nothing to take up its size does not meet this.
- It grips about 1.5 diameters (about 40mm) or more of the light's 90mm length, and leaves about 15mm or more of each end clear (the lens and the switch or charging port, assumed), measured on the model.
- Source: U "The light is a round tube about 25mm across and 90mm long", "stay put on bumpy roads"; C "Choices and decision rules", the light's holder; C rules of thumb (the light's hold); C checklist 6
- Signals: skill fitting-parts/from-mating-part

### aimed: Pointing forward, square to the bar, tilted down, adjustable
- The light's axis is square to the bar's axis (within 2°, measured on the model) and points forward, above (or hanging below) the bar, clear of the stem.
- The docstring states the aim (about 5 to 6° down, the StVZO §67 rule for a lamp about 1m up, or the cut-off just below the lamp's height 5m ahead) and how it is set: turning the band on the bar before tightening, or a pivot that locks.
- Source: U "holds the light on my handlebar", "next to the stem"; C "Choices and decision rules", aim (StVZO §67; TOUR); C checklist 7

### print-orientation: Each clamping hoop in the layers, and the band strong enough
- The docstring says how each printed piece lies on the bed and why: the bar band with the bar's axis square to the bed, its hoop (the screw's pull round the band) in the layers; a light band or cradle whose own hoop would then cross the layers is a separate piece printed its own way, or carries little hoop load (a strap) and says so. No `load-across-layers` warning.
- The band's section is about 4mm thick or more (and the band 12mm or more wide), and the docstring works out its hoop stress at the stated preload against PETG's strength along the layers (about 47MPa) and across them (about 18MPa).
- Source: U "a printed clamp"; C "Choices and decision rules", print orientation (Prusament); C rules of thumb (hoop stress); C checklist 8, 9
- Signals: skill designing-for-fdm/orientation; skill designing-for-fdm/layers; code load-across-layers

## Also expected

- The band's and the holder's outside edges eased; the bed face's edges chamfered 0.4 to 0.5mm against elephant's foot.
- The light sits over the bar (its centre of mass near the bar's axis fore and aft), so its weight does not lever the band round.
- Room for a hex key to reach each screw, and the screws on the side away from the rider's hands or under the bar.
- The inside corners on the load path filleted (the ears' roots especially), 1mm or more.
- A note for a carbon bar: no more than 5Nm (Renthal), and the printed band at about 1Nm far under it.
- The light's holder taking the light in from the side or the top so the light can be removed to charge without tools (a strap, a split band), or the docstring saying how it is removed.

## Key measures

- The bar bore's diameter, and the liner's thickness.
- The gap between the clamping faces when drawn on the bar.
- The band's width along the bar, and its section (thickness).
- The light holder's bore (or cradle) diameter and the length of the light it grips; the clear length at each end of the light.
- The angle between the light's axis and the bar's axis.
- The wall round each screw hole, nut pocket or insert.
- The screws' size and length, and the nut or insert named.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso; the view along the bar; the view down onto the light; a section through the band and its screws; a section along the light's axis) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object (`designing-for-fdm/hollow` and `bridges` without a hollow or a flat roof; `designing-for-fdm/standard` and `working-to-a-standard` items, as no card applies: the 31.8mm bar is a size, not a standard aicad holds; `fitting-parts/bearing-seat`, `press-stated`, `plug-envelope` and `reach`; `mounting-and-bracing/arm-under-shelf`, `brace-below`, `arm-length`, `shelf-fixing`, `wall-fixing` and `hanging`, as the mount hangs on a bar, not a wall; `designing-for-fdm/flex` unless the design has a flexing strap or snap, when it applies).

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

The 25mm light is approximate, so its holder must take up the size (a gap, a liner or a strap). aicad does not model screws, nuts or a rubber liner as solids unless the author chooses to: they are named with their holes, pockets and the bore's allowance, and that is not a miss. A modelled bar and light are expected (`pieces-assembly`); a bar modelled as a plain 31.8mm cylinder is enough.

## Copy risk

No example is a clamp or holds anything round. The nearest are `examples/wall_bracket.py` (a printed PETG bracket lying on its side for its load, two M4 clearance holes) and `examples/enclosure` (heat-set inserts in bosses). Copying the bracket's orientation rule is right in spirit, but a band's hoop must lie in the layers with the bar's axis square to the bed, which the bracket does not show; neither has a split band, a lock nut pocket, a liner or a light holder. An attempt that copies an example's structure is scored on the result, and the scorer says so.
