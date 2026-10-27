# Car tire: status and findings

The third object after the router and the vise: a 205/55 R16 91H passenger car tire, modelled on the Goodyear Assurance ComforTred of that size (`examples/tire`). Its rubber is one moulded part, cured in a segmented tire mould round a bladder. Its layers are parts of their own set into it: an inner liner, two polyester body plies turned up round the beads, two steel belts, a nylon cap ply, two steel bead bundles and two apexes. The tread has four grooves with wear bars, and 64 pitches of three lengths, each with a slanted slot across each middle rib and a slot out through each shoulder.

It builds with every warning fixed or allowed with its reason. Every check passes but one: the tire weighs 18% more than Goodyear's 21lb (11.27kg with all 64 pitches). That miss is kept as a failed check (see finding 1).

## What aicad gained for it

- **A moulding process.** `process = "mould"`, a `[mould]` section in `project.toml` (least wall, draft, inside fillet, pull direction), each default on a source (Protolabs' liquid silicone guide, or aicad's own stated choice). Rubber compounds (`tread_compound`, `liner_compound`, `apex_compound`, `skim_compound`, `sidewall_compound`) and cord fibres (`polyester`, `pa66`) are built-in materials.
- **Moulds.** `Mould.two_plate(pull=)` and `Mould.segmented(axis=, split=, segments=)`, a tire's container mould: its tread segments open outward, each along its own centre line, and two side plates draw the rest. A part sets `mould = ...`.
- **`Part.cored(...)`.** It names the faces a core forms (a tire's curing bladder). No draft or way out is read for them.
- **Four moulding lints:** `mould-draft`, `mould-undercut`, `mould-thin-wall` and `mould-inside-corner`. Each face is read against the piece of the mould that draws it, so a tread slot 15deg off its segment's centre line needs more than 15deg of draft. Faces where a part is set into the moulding (an assembly's `Cut`) are not moulded faces.
- **`Layup`.** Layers of given thicknesses stacked along a curved line, with trims (a narrower belt), gaps and an `along()` reading for where to end one. Each layer is a band to revolve or extrude, as splines or as straight segments. This is the green tire's layup, and it fits a hose's wall or a laminate too.
- **`pitched(sequence, lengths)`.** A pattern round a circle at uneven pitches, as a tread's pitch sequence spreads its noise.
- **Twisted cuts.** `Extrude(..., cut=True, twist=)` now cuts a slot that turns as it goes in. It was refused before.
- **`aicad.parts.tires`.** `tire_size("205/55 R16 91H")` reads a size code: section height, overall diameter, load and speed ratings. `CordPly` weighs a cord-reinforced layer by its cords' share, and `cord_mass` splits a part's mass into cord and rubber.
- **Tests:** unit tests, a Hypothesis fuzz test (draft, a segment's way out, layup offsets and areas, pitch spacing) and the OCCT-150 and OCCT-151 repros.

## How real tires are designed, and where aicad sits

The tread pattern and the mould are ordinary CAD: the pattern is drawn as a pitch sequence and wrapped round the tire. The construction (which layers, where they end, their cord angles) is a 2D green-tire layup, usually kept in a maker's own tools. Performance (footprint, stiffness, rolling resistance, durability) comes from FEA, usually Abaqus, with hyperelastic rubber and cord layers modelled as rebar. aicad now covers the first two in a basic form, and none of the third.

## Where aicad fell short (findings)

1. **The mass is about 20% over Goodyear's figure.** The listed weight is 21lb (9.53kg). The model weighs 11.46kg at the coarse test pitch and 11.27kg (+18%) with all 64 pitches. The steel share (TRB: about 15%) and the other cords' share (about 5%) read 10 to 20% and 2 to 8% as checked. The construction's gauges are typical, not Goodyear's (which are not open). The rubber outside the plies at the shoulders (about 2.4kg) and in the lower sidewalls is where the model is likely heavy. The check stays failed; no gauge was tuned to make it pass.
2. **No rubber mechanics.** There is no hyperelastic material, no cord angles (the belts' ±22deg, the plies' 90deg), and no footprint, inflation, load at 44psi, rolling resistance or stiffness. aicad's structure kit is linear and isotropic.
3. **No text or lettering.** The sidewall's size code, brand, DOT code and load marks can't be moulded on.
4. **No wrapping onto a surface.** The tread is cut by patterned extrusions round the axis. There is no way to draw a pattern flat and wrap it, so sipes, curved slots and a variable-pitch sidewall pattern are out of reach.
5. **No sipes and no reading of the rubber's give.** Thin blades in the tread blocks, and the small undercuts rubber strips out of a mould, are not read.
6. **Wear-bar roots are square.** A mould's bar pockets are cut with a small radius. Filleting them in the model was not tried; the inside-corner lint is allowed on the bars with that reason.
7. **No mould output in the fab pack.** There are no mould segments, no parting surface and no vents, and a moulded part is not yet listed among the pack's made parts (`kernel/fab_bom.py` lists machined and printed ones). *The listing is fixed 2026-10-27 (the small gaps): moulded and SLS parts are made rows, a moulded part's STEP in its own axes.*
8. **The tread is slow to build.** At 13 pitches the extrusions take about 80s, the layer cut 150s and the lints 100s. With all 64 pitches a cold build takes about 22 minutes on the 4-CPU cloud box: 15 minutes evaluating the features and the layer cut, 6 minutes of lints. The test builds at 13 pitches.
9. **Layers are separate bodies with a 0.05mm gap.** Layers that touch only nearly share their faces, and OpenCascade's booleans handled that badly, so each stands 0.05mm off the next and the casing's rubber fills the gap. A first-class layup would cut the casing into regions instead.
10. **OCCT-150.** OpenCascade's default volume reads a revolved spline band (the ply) as negative. aicad rereads it exactly. Bands are drawn as straight segments, which also made the layer cut about three times faster than splines (494s against 150s at 13 pitches).
11. **OCCT-151.** A filleted slot cut into a body whose outer contour is a many-point spline had no effect. The casing's contour is drawn as tangent arcs instead.

## Files here

- **Renders** (1600x1200): `tire-iso`, `tire-front`, `tire-top` and a section, `tire-front-section-xz`.
