# Slat bed: the conventional design (the scorer's reference)

**Not shown to the practice agents.** The must-haves for `TASKS.md`'s queen slat bed. Each comes from `docs/superpowers/research/2026-10-03-slat-bed-conventions.md` (cited as R, with its checklist line) or from the user's own words in `TASKS.md` (cited as U).

## Scoring (strict, as the M2d re-run)

For each attempt the scorer:
- reads the code;
- runs `uv run aicad test` on the project, builds it and reads every diagnostic;
- renders it: iso, front, a top view with the mattress area visible, and sections through a rail-to-post joint and across the slats;
- measures every number below with `uv run aicad measure`.

An attempt is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have below; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object.

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Name each miss with its must-have or its Check item's full id, and classify it:
- **language:** aicad cannot express it;
- **guidance:** a skill, the README or an example was silent or misleading;
- **author:** expressible, and the guidance was clear.

Hardware the catalog lacks (bed bolts, barrel nuts, hook plates) may be modelled as the holes, pockets and mortises it needs plus a named bill of materials, as the M2d brief allows ("the closest honest design"). That is not a miss. Leaving out the holes is a miss.

## Must-haves

1. **One part per piece, in an `Assembly`.**
   - The pieces: four posts; the head end and the foot end (a rail, or rails, and a headboard or footboard between each pair of posts); two side rails; a ledger on each side rail; the slats; a centre rail with its legs.
   - Each piece is a `Part` of solid oak, or another named wood for hidden parts. Plywood slats are acceptable only with a stated reason.
   - Source: R checklist 1; U "solid oak".
2. **The bed comes apart: knock-down side-rail joints.**
   - Each of the four side-rail-to-post joints is a named knock-down fastener: a bed bolt with a barrel nut, or a hook plate and slot, or a bolt and cross-dowel. It is shown by its holes or mortises in the post and the rail, not by glue or a wood-kit joint that would be glued.
   - The rail locates in the post by a stub tenon of 12–20mm, or by flush hook plates.
   - For bed bolts: the bolt is at least 9.5mm (3/8in) across, with a hole through the post and a nut pocket in the rail's inside face.
   - The head end and the foot end may be glued.
   - Source: R checklist 2, 3, 4; U "it has to come apart".
3. **Turned posts, square where they join.**
   - Each post is turned (a `Revolve` profile, or a revolved section) between square blocks.
   - It is square over the whole height of every rail, headboard and footboard joint, with some square left above and below.
   - The post section is 57–100mm square (75–90mm typical).
   - Source: R checklist 5, 6; U "four turned posts".
4. **The mattress fits.**
   - The inside width, between the side rails, is 1524 + 25 to 90mm: **1549–1614mm**.
   - The inside length, between the head and foot ends or posts, is 2032 + 25 to 90mm: **2057–2122mm**.
   - Source: R checklist 8, mattress table (queen 60 × 80in); U.
5. **Ledgers.**
   - A ledger (or a rebate, or angle iron) runs the full length of each side rail's inside face. It is glued and screwed: the kit, or holes plus a stated fixing.
   - ~~The ledger's top is below the rail's top by the slat's thickness plus 0–50mm.~~ *Struck by the controller after scoring (2026-10-03): the research contradicts itself here ("near its bottom edge" against this range); see its reconciliation. The ledger's height is recorded, not scored.*
   - Source: R checklist 9, 10.
6. **Slats.**
   - Each slat is at least 75mm wide and 19mm thick.
   - The gap between slats is at most **75mm** (a foam mattress with no box spring).
   - At least the centre slat is fixed to the ledger: a screw hole, dowel, notch or spacer strip.
   - The slats are a part pattern, or a loop of parts, spanning from ledger to centre rail. Each slat rests on the ledger and on the centre rail.
   - Source: R checklist 11, 12, 13; U "flat wooden slats ... no box spring".
7. **The centre support** (a queen is wider than a US full).
   - A centre rail runs head to foot, with at least one leg to the floor: at least 5 legs in total with the posts.
   - Its top is flush with the ledgers' tops.
   - Its ends rest in brackets, hangers or notches on the end rails.
   - Source: R checklist 14, 15; U "shouldn't ... sag in the middle".
8. **A headboard taller than the footboard.** The headboard's top, or the head posts', is higher than the foot end's. Source: U.
9. **Heights.**
   - The rail is 125–200mm tall and 22–45mm thick.
   - The mattress top is 450–640mm above the floor. That is the slat top plus the 254mm mattress; measure the slat top.
   - Source: R checklist 7, 17.
10. **Wood movement.** A solid headboard or footboard panel wider than about 150mm floats in a groove, with room to move: not glued edge to edge into a frame. A board in a mortise is 1.5–3mm short of the mortise's length. Source: R checklist 16; research 2026-10-01 cross-cutting finding 2.
11. **Loads stated.**
    - The slats' tops carry the mattress: a payload `load=` into them, or into the ledgers' or centre rail's seats.
    - Each post's foot and each centre leg's foot is `load="up"` (the floor).
    - No `load-unsupported` or `load-unstated` left unexplained.
    - Source: `designing-an-object/loads`.

Also expected, not a separate must-have:
- slats fixed so the rails can't spread;
- two bed bolts at one post offset vertically;
- bolt cover caps named;
- the turned profile's beads, coves and taper to the foot;
- a finial or flat top.

Key measures:
- the inside width and length;
- the slat width, gap and count;
- the ledger's drop below the rail top;
- the post section;
- the square block's extent against the rail's joint height;
- the rail section;
- the slat-top height;
- the headboard's top against the footboard's top;
- the leg count.
