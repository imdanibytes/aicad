# Freeform surfacing, round two (plan rev 2, item 11)

**Goal.** Close the freeform gaps the mouse, the drill and the tire left open: draft on curved faces, G2 fillets that
end on a face or meet at a corner, variable-radius fillets, drafted lettering, a flat pattern wrapped onto a surface,
and surfaces fitted to curves in two directions (a curve network, a Gordon surface), with the mouse remodelled on
them and on closed splines.

**Sources of the gap.** The mouse's findings 2 to 5 (G1-only fillets, no variable fillets, draft only on planes, no
closed spline, no curve network), the drill's 1 to 3 and 7 (letters undrafted, OCCT-200; the fillet across a flat/G2
seam; G2 only round closed loops; `Draft` refuses curved faces), the tire's 3 and 4 (no sidewall text, no wrapping),
the path sweeps' open items (no curve network; the mouse not on closed splines) and the organic shapes' finding 3
(`Loft` through spline sections still has the knot blow-up, OCCT-350).

**Out of scope** (said in the outcome): drafting a doubly-curved face (a lofted dome has no line to tilt about: its
draft is set by its sections, and the draft lint reads it), class-A surface fairing, a true n-sided G2 patch solver
(corner patches use OCCT's plate filling and are measured), wrapping onto a doubly-curved face without distortion
(it is reported), branching blobs.

## Draft on curved faces

`Draft(faces, angle, neutral)` takes any face that is **ruled along the pull**: every line through it along the
neutral plane's normal stays on it (a cylinder standing along the pull, the side of a spline outline's extrude, a
plane as before).

- A cylinder (a round boss, a bore) goes through OCCT's own draft (`BRepOffsetAPI_DraftAngle`), which turns it into a
  cone. The plane-only checks that follow (siblings, angles) read the face's rulings instead of its plane's normal.
- A face OCCT cannot draft (a spline prism's side, OCCT-161) goes through aicad's own route (`faceops.ruled_draft`):
  the face's rim at each end (an edge at one height along the pull) is offset in its plane by `(h - h0)·tan(angle)`
  into the material (out of it for a negative angle), the new face is the ruled face between the two offsets, and the
  face across the far rim (a plane square to the pull: the boss's top, the pocket's floor) is rebuilt with the offset
  edge in place of the old one. The faces are sewn back into the solid, every tag carried.
- The route takes a loop of faces that meet tangent along their rulings (a smooth outline: an oval, a slot of a spline
  and arcs), or a face whose rulings are a periodic seam. Refused, each naming the face: a face that is not ruled
  along the pull ("draft its sections instead"), a rim that is not at one height, a far rim whose neighbour is not a
  plane square to the pull ("draft before you round that edge"), a loop with a sharp corner between a spline face and
  its neighbour, or one that runs on into a face not drafted ("draft the whole outline").
- The angle is still set, not added: a ruled face stands along the pull, so its lean is 0 and the two agree.

## Fillets

- **Variable radius.** `Fillet(r=(r0, r1), ...)` runs the radius from `r0` at the start of each edge chain to `r1` at
  its end (OCCT's linear law, `Add(r1, r2, edge)`), and `Fillet(r=[(t, r), ...])` sets it at fractions of the chain
  (OCCT's `SetRadius` law through the points). The chain's direction is OCCT's, so which end is `start` is read from
  the chain's first vertex: `between()` names the faces as before. Works with `continuity="G2"` (the G2 blend keeps
  the springs, whatever the radius).
- **Open G2 rims.** A G2 chain that ends on a third face: the blend's end section lies in that face (a plane: a box's
  end, a slot's flat), and the face is rebuilt with the section curve in place of the rolling ball's arc. An end
  face that is not planar, or that the section leaves, is refused.
- **G2 corner patches.** Where three rounds meet, the rolling ball leaves a corner patch (a sphere, or a setback
  face). Each edge blend ends on the patch with its own G2 section, and the patch is rebuilt from those sections by
  OCCT's plate filling (`BRepOffsetAPI_MakeFilling`), constrained G2 to each blend. The patch is measured after: a
  curvature jump over `G2_CORNER` (5% of 1/r) across any of its edges is a note naming the jump; `smooth(..., "G2")`
  reads it like any other edge.
- **The fillet across a flat/G2 seam** (the drill's finding 2): reproduced first (pure OCP), then fixed or recorded.

## Lettering drafted

`Extrude(Sketch.text(...), taper=...)` builds: each glyph's outline is offset by aicad itself (`lettering.inset`):
each edge sampled, its points moved along the outline's inward normal, each corner's two ends meeting at the mitre of
the two offset tangents, each edge refitted as one B-spline through its moved points (a line stays a line). The
glyph's prism is the ruled face from each edge to its offset, the glyph face and the inset face, sewn. Refused: an
inset that leaves the glyph (a stroke thinner than twice the inset), naming the glyph. OCCT-200 stays recorded; its
entry gains the way round.

## Wrap

`Wrap(sketch, onto=face, depth=, cut=False, at=(a, b))`: a flat sketch laid onto a curved face and raised `depth` off
it along its normal (or sunk into it, `cut=True`).

- The sketch's u runs along the face's u (round a cylinder, round a tire's sidewall), its v along the face's v, both
  by arc length from the anchor `at` (the face's centre by default): exact on a cylinder or cone, stretched on a
  doubly-curved face, where the build reports the largest stretch (`wrap-stretch`, info).
- Each sketch edge is mapped point by point into the face's (u, v) and refitted as a 2D B-spline on the surface;
  the wrapped face is thickened by OCCT's simple offset, from 0.05mm inside the face to `depth` out (or in), and fused
  or cut. Faces: `top` (the far face), `side`.
- The tire gains its sidewall text (the size code) and siped tread blocks; the drill keeps its `until` lettering.

## Curve networks (Gordon surfaces)

`Skin(rings, guides=[curve, ...])`: the skin passes through every ring and every guide. A guide is a list of points
(an open curve) or an open `Spine.spline`, running from the first ring to the last and crossing every ring between.

- The Gordon surface: `S = S_rings + S_guides - T`, where `S_rings` skins the rings along the guides' common
  parameters, `S_guides` skins the guides round the rings', and `T` is the tensor surface through the crossings. The
  rings are re-interpolated so that guide j crosses each at the same parameter (its mean), and the guides likewise;
  the three surfaces are brought to common degrees and knots (OCCT's degree elevation and knot insertion) and their
  poles summed: exact, one face, no sampling fit.
- Refused: a guide that misses a ring (the gap, the ring and the guide named), guides that cross the rings in a
  different order round them, fewer than two guides, a tip with guides (v1).
- `wall=`, `open=` work: the inner network is the outer one's rings and guides moved in along the surface's normal.
- `Loft` and `Sweep(sections=)` through spline sections share their sections' parameters (OCCT-350's fix, as `Skin`).

## The mouse remodelled

The shell is one `Skin` network: rings at heights through the foot outline (a closed `Sketch.spline`, no seam
corners), guides the ridge over the top and the side profile, hollow by `wall=` open at the foot. No end caps, so no
nose and tail fillets; the base's outline is the same closed spline. Its checks, posts, slits and moulding lints keep
their meaning.

## OCCT issues

Block 470-479. Every misbehaviour found gets an entry, an Index row and a pure-OCP repro.

## Plan

1. Variable-radius fillets; tests.
2. G2 open rims and corner patches (`blends`); tests, fuzz.
3. Curved-face draft (`faceops`); tests, fuzz.
4. Drafted lettering; drill letters drafted; tests, fuzz.
5. `Wrap`; tire sidewall text; tests, fuzz.
6. `Skin(guides=)` Gordon networks; `Loft` parameters (OCCT-350); tests, fuzz.
7. The mouse remodelled; the flat/G2 seam fillet.
8. Docs (feature reference, guides), review, fix batch, renders, outcome.
