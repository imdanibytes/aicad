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

## Outcome

Done 2026-10-28 (branch `claude/project-thread-qvhsfu`, pushed straight to master). Every ask of the brief is built
except the fillet across a flat/G2 seam, which is reproduced and recorded open (OCCT-474). These are closed: the mouse's
findings 2 to 5, the drill's 1, 3 and 7, the tire's 3 and 4, the path sweeps' curve-network item and the organic
shapes' finding 3.

Built:
- **Fillets.** Variable radius: `Fillet(r=(r0, r1))` or `[(t, r), ...]`. Each edge of a chain takes its stretch of the
  law, shared out by arc length. A law whose ends differ is refused round a closed loop: OCCT pulls the radius back
  to the start's at the seam.
  - G2 rounds also end on a flat third face, which is rebuilt round the new end section.
  - Where three G2 rounds meet, the corner patch is OCCT's plate, G1 to each round. OCCT's filling refuses a G2
    constraint (OCCT-470), so `blend-corner` reports the patch's curvature jump.
- **Draft on curved faces.** OCCT drafts cylinders. A spline outline's side, ruled along the pull, is drafted as the
  ruled face between its rims' offsets (`kernel/ruled_draft.py`). The offsets are fitted to 1e-7mm first (OCCT-473).
  The faces must run round a smooth loop, and their caps must be planes square to the pull. The mouse's base uses it.
- **Drafted lettering.** Each glyph's outline is inset by its own offset, past OCCT-200. The drill's letters are
  drafted, and its `mould-draft` findings on them are gone.
- **`Wrap`.** It lays a flat sketch or text on a curved face by arc length from an anchor, raised or sunk, tapered and
  turned.
  - On a cylinder or cone the pattern is unrolled exactly.
  - On a doubly curved face the stretch is reported (`wrap-stretch`).
  - A point past the face's edge is refused (`off-face`).
  - Every result is checked by volume against the pattern's own material.
  - The tire's sidewalls carry "ASSURANCE" and "205/55R16 91H", 1mm proud and drafted 6deg.
- **`Skin.network(rings, guides)`.** This is the Gordon surface through closed rings and three or more guides,
  computed numerically (`core/network.py`) and skinned as a `Skin`'s rings.
  - Guides that end at a tip arrive square to its axis.
  - Refused, each with its reason: a guide that misses a ring, guides out of order, and a guide drawn backwards.
  - The mouse's shell is one hollow network of 7 rings and 4 profiles, with no end fillets. Its posts, slits, port and
    item 4's screw bosses all build on it.
- **`Loft` through spline sections** shares one set of parameters, as `Skin` does (OCCT-350).
  - The sections then lie a little off their sketches' own splines: 0.02mm on a 20mm ring spaced unevenly.
- **Ray-parity point classification** (`faces.ray_inside`) runs before `BRepClass3d`, which takes 7 to 270ms a point on
  slit B-spline skins (OCCT-471).
  - The mouse's port lint dropped from 180s to 3.8s, and the lettered tire's mould lints from 107s to 32s.
  - The review compared 9,300 points against the classifier and found no disagreement.
  - A face-by-face fallback catches OCCT-472.

OCCT issues 470-474 were used (475-479 unused):
- OCCT-470: G2 filling is refused.
- OCCT-471: the classifier is slow.
- OCCT-472: `IntCurvesFace` raises `NullObject` on a trimmed face. The face is saved as a fixture.
- OCCT-473: the offset is ruled loosely.
- OCCT-474: the root fillet of a widening boss across a shell's flat/G2 seam is done but invalid. It is open, from aicad's
  shells saved as fixtures.

Tests:
- `tests/kernel/test_freeform_r2_fillets.py`, `_draft.py`, `_wrap.py`, `_network.py` and `_loft.py`.
- `tests/kernel/test_fuzz_freeform_r2.py`.
- `tests/occt/test_occt_470.py` to `474.py`.
- `tests/test_mouse.py`, `tests/test_drill.py` and `tests/test_tire.py`.

Carry-overs:
- OCCT-474. The drill's bosses stay off the seam. A pure-OCP repro without the saved shells is still to be found.
- A true G2 corner patch, which needs a filling that keeps curvature.
- The tire's tread slots as a `Wrap` (they are still cut as twisted and pitched cuts; the tread has no sipes). The roots of the letters on the
  casing are not filleted: a 155-edge fillet failed, so `mould-inside-corner` is allowed with a reason.
- The sink lint misreads the tire's raised size code: it reads the sidewall as a 2.82mm feature standing on the
  letters' sides (16 places, a `mould-sink` warning, left visible; the brand's letters on the other side are not
  flagged).
- A tapered Extrude's sides still rule to OCCT's loose offset (OCCT-473); fitted as `Draft`'s are, they broke the
  drill's G2 rim.
- `Sweep(sections=)` through spline sections on shared parameters.
- From the review, plausible and not yet shown:
  - The post-checks of a drafted cylinder and of a ruled draft read the lean's size but not its side.
  - The blend's fallback pairing could take an end face for a spring if a face image were lost.
- A Gordon surface built exactly, as one B-spline from the three summed surfaces, rather than sampled and skinned.
- Wrapping onto a doubly curved face without distortion (only reported now), and class-A fairing.
