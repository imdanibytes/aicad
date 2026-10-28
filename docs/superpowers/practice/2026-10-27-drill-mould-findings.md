# Injection-moulded drill housing: status and findings

The fifth generality test after the router, the vise, the tire and the mouse: the housing of a 12V cordless drill-driver (`examples/drill`), two clamshell halves injection moulded in ABS, 129 x 46 x 177mm, parted on the drill's middle plane. Daniel asked for more devices that aicad would struggle with. This one was aimed at the mouse's open carry-overs: draft on curved faces, G2 fillets, extrude up to a face, a parting surface, and lettering (the tire's gap).

It builds with its one check passing (the halves do not interfere). The moulding lints report two things, both true of the model, and they stay visible:
- the letters' sides are undrafted, because OCCT cannot draft a font's outline (OCCT-200);
- the counterbores' floors and the letters' feet are sharp inside corners.

## What aicad gained for it

- **G2 fillets: `Fillet(r, ..., continuity="G2")`.** The rolling ball is built first. Then each of its round faces that lies between two kept faces is replaced by one B-spline blend (`kernel/blends.py`):
  - Each cross-section's poles are set so the section meets both faces with the same tangent and curvature (degree 5).
  - The sections are interpolated along the rim, periodically on a closed rim, and the stations double until the blend lies within 2e-4mm of both faces.
  - `smooth(a, b, "G2")` passes on both sides. The curvature jump reads about 1e-9 per mm, where the rolling ball's reads 1/r.
  - It works on a slot, on a cylinder's rim, and on a tapered rim of spline outlines. It shells (the drill's halves), and a later `until` boss stops on its inside.
  - Refused: a rim that is not a closed loop between two faces, and a corner where three rounds meet ("cannot be made G2").
- **Extrude up to a face: `Extrude(sketch, until=face or [faces], offset=...)`** (`kernel/until.py`).
  - The sketch is swept past the faces, the faces split the prism (`BRepAlgoAPI_Splitter`), and the piece holding the sketch is the tool.
  - `offset` moves the faces out of their material, or into it when negative: a letter raised 0.4mm, a dent sunk 0.4mm, a counterbore stopped 3mm short of the parting plane.
  - The tool's end is tagged `end`, its sides `side[key]`, from the splitter's history.
  - A section that the faces do not stop over its whole area is refused, with the place where it runs past. That refusal found two real mistakes in the drill: a boss that a through vent had cut in two, and a logo that ran off the flat face onto the round.
  - The drill's bosses grow from the parting plane to the wall's inside, so no heights are read off by hand. That was the mouse's finding 1.
- **Lettering: `Sketch.text(text, size, font=...)`** (`kernel/lettering.py`). It gives one face per glyph, in DejaVu (matplotlib's copy, so every machine draws the same letters).
  - The text is extruded raised, sunk (`cut=True`), or `until=` a face, curved faces included.
  - A taper is refused, naming OCCT-200. A letter's sides stand square to its face, and the draft lint reports them.
- **A tapered extrude of a spline outline** (the mouse's finding 3, OCCT-161). `taper=` now works on a sketch with a spline:
  - A smooth outline (all edges meeting tangent) gets exact ruled sides: each edge is joined to its offset curve at the far end (`sweeps._ruled_draft`).
  - An outline with corners is swept by OCCT's `MakeDraft` (`sweeps._drafted_sweep`). It cannot take holes yet.
  - `MakeDraft` alone left a 0.016mm gap closing the drill's 20-edge outline, which is why smooth outlines take the ruled route.
  - The draft lint reads the sides at the taper, to 0.05deg.
- **Moulding lints cite a plastic's sources for a plastic part.** The drill's ABS findings had cited liquid silicone rubber and said "rubber tears from it". `mould_rules.cited` now picks rubber's sources for the elastomers (`ELASTOMERS`) and the plastic injection moulding's sources (Protolabs, Fabcon) for everything else.
- **OCCT-200** (new): `MakeDraft` raises `Standard_OutOfRange` on DejaVu Sans Bold's "C". The other routes fail too:
  - a 2D offset fails on "S" and "D";
  - `ConvertFace` followed by `MakeDraft` crashes the process.

  Its repro test is pure OCP. OCCT-161's entry now records the way round.
- **Tests.**
  - `tests/kernel/test_drill_features.py`: G2, until, lettering and the ruled taper, with their refusals.
  - `tests/kernel/test_fuzz_drill.py`: the G2 rim on random slots and radii, an `until` boss anywhere under a G2 round with a random rise, and ruled sides at a random taper.
  - `tests/occt/test_occt_200.py`.
  - `tests/test_drill.py` (slow).
  - The mould lints test of the tapered spline outline now checks that it builds and that its draft reads at the taper.

## Where aicad fell short (findings)

1. **Lettering cannot be drafted** (OCCT-200). A moulded letter needs its sides drafted, like any other wall, or the mould tears it. OCCT's three routes all fail on ordinary glyphs, so the letters stand square and the lint says so. A way round would be a loft from each glyph to an inset copy built by our own offset of its B-spline outline (the 2D offset is what fails), or a convex-hull test that falls back per glyph.
2. **A fillet across the seam between a flat face and a G2 round fails.** A boss at (136, 152) stood partly under the flat end and partly under the nose's round. Its root fillet (r 1mm) failed on the two edges crossing the seam, "no size down to 0.01mm works", so the boss was moved in to (128, 152). The G2 blend is sewn at 1e-3mm. The seam's edge tolerance may be the cause, or the rolling ball running from a plane onto a B-spline. This is not yet split into a pure-OCP repro.
3. **G2 only along a closed loop between two faces.** An open rim, a rim ending on a third face, and a corner where three rounds meet are refused. A vertex blend (a G2 corner patch, as a class-A surface tool makes) is the missing piece. Variable-radius fillets are also still missing.
4. **"Through" means through everything.** The vents were through cuts, and one cut a screw boss in two. aicad has no "up to next face". `until=` covers it only when the faces are named.
   *Addressed 2026-10-27 (`kernel.walls`): a through cut stops at the wall it starts in, and an add `Extrude(until="next")` grows to the faces its section meets first.*
5. **No parting surface, and the lints read a two-plate mould by facing.** The drill's parting line is the flat plane y = 0, so it did not need one. A drill whose parting line steps (round the trigger, or the chuck's collar) would. There is still no shut-off, slide or lifter model, and gates, ejector pins and cooling are out of scope.
6. **No sink-mark lint.** The 9mm bosses on a 2mm wall would sink on the outside. The usual rule makes a boss's wall about 60% of the nominal wall, cored out round the screw. Nothing reads that, and ribs are not a feature either.
7. **`Draft` still refuses curved faces.** The halves are drafted by the taper of their outline, and the G2 round draws out by its facing. A curved face added later, such as a scoop in the grip, could not be drafted by itself.
8. **Build time.**
   - Each half builds in about 70 to 90s cold on the 4-CPU cloud box, and the assembly with its lints and render in about 200s.
   - The G2 blend's stations, the lettering's per-glyph splits and booleans, and the optimal bounding boxes of the B-spline faces (`AddOptimal`, 15s in one half's profile) are the main costs.
   - `until` now only splits the prism with the faces whose boxes meet it.
9. **The lint was right about a sliver.** The trigger pocket's back face first stood 0.15mm inside the grip's inner wall. `mould-thin-wall` caught it, and the pocket was moved. This one is not a shortfall: the lints earn their keep on a moulding.

## Not modelled (what the drill still lacks)

- The motor, gearbox, chuck, trigger switch, forward/reverse slider, LED and battery, with the mounts that hold them. The housing has no ribs or saddles for the motor.
- The battery's rails and latch, and the belt clip.
- A rubber overmould on the grip (a two-shot moulding).
- The screws themselves. The pilots and counterbores are sized for 3mm plastite screws, but no fastener part is placed.

## Follow-up 2026-10-28: the screws and the bosses (finding 6, "the screws themselves")

The hardware-fits spec (§5) adds thread-forming screws for plastics, EJOT PT / Plastite sizes `PT_K22` to `PT_K50`, with EJOT's design table by plastic: pilot, boss outside diameter and engagement, each as a multiple of d.

`hole.pilot(PT_K30, "forming", material="abs", wall=2*mm)` reads the table:
- a 2.4mm pilot;
- a boss wall of at least 1.8mm, checked as `pilot wall`;
- 6mm engaged.

The left half's clearance holes are `hole.clearance(PT_K30)`, drilled 3mm from the counterbores' floors. The fab pack now finds the five screws and sizes them from the PT series' own lengths: "PT K30x10 (EJOT WN 1452 pan head)", a 3mm grip and 7mm engaged.

The sink rule is read too. The new info lint `mould-boss-sink` notes that the bosses' 3.3mm walls are over 60% of the 2mm wall they stand on. Coring is the fix, and it is not modelled. The lint is info level because the table's own 2·d boss usually exceeds 60% of a thin wall, so the risk is cosmetic. Ribs are still not a feature.
