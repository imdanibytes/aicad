# Raise a pine platform bed by 50mm (woodwork, pine; an assembly): the conventional change (the scorer's reference)

Modification. The session starts from `start/`, a bed that builds, passes `aicad test` and meets every must-have below not marked `(the change)` (`START-CHECK.md`). `R` is `docs/superpowers/research/2026-10-03-slat-bed-conventions.md` (its checklist line, counted from the top: R checklist 3 is the third `- [ ]` line, or its section); `MJ` is the `making-joints` skill; `U` is the user's words in `task.md`. This is the scorer's reference; never shown to an agent.

The start: four 70mm pine legs 330mm tall, their tops flush with four 150 × 38mm rails (rail bottoms 180mm off the floor), each rail held by a 3/8in bed bolt and located by a 12mm stub tenon; ledgers 38mm square on the side rails; thirteen 89 × 19mm slats on a 150mm pitch, their tops at 300mm; the mattress top about 500mm (an assumed 200mm mattress). Raised 50mm: legs 380mm, everything they carry 50mm higher, the slats' tops at 350mm, the mattress top about 550mm (still inside 450 to 640mm).

## Must-haves

### pieces: One part per piece, in an Assembly
- Four legs, two side rails, two end rails, two ledgers and the slats (a part pattern), each a pine `Part`, placed by an `Assembly`; `process = "none"`.
- Source: R checklist 1; designing-an-object pieces; U "a pine single bed"
- Signals: skill designing-an-object/pieces

### knock-down: Rails bolted to the legs with bed bolts
- Each rail-to-leg joint is a bed bolt modelled as its holes: a hole of at least 3/8in (9.5mm) bolt's clearance through the leg from its outer face, with a counterbore for the head, on into the rail's end, and a nut pocket in the rail's inside face on the bolt's axis; the bolt named in the bill of materials (with its covers).
- The rail locates in the leg by a stub tenon 12 to 20mm long in a mortise; nothing is glued.
- The two bolts at each leg are offset in height by more than a bolt's hole, so they pass (a `check()`).
- Source: R checklist 2, 3, 4; R §1 "Rules of thumb", bed bolts; U "the rails bolted to the legs"
- Signals: skill making-joints/corner-joint

### mattress-fit: The mattress fits
- The inside, between the rails, is the mattress plus 25 to 90mm in total each way: 925 to 990mm wide and 1925 to 1990mm long (930 × 1930mm in the start), measured.
- No centre rail is needed: the inside is narrower than a US full (about 1400mm).
- Source: R checklist 8, 14; R §1 mattress table (EU 90 × 190cm is the user's); U "a 90 × 190cm mattress"

### rails-and-legs: Rails and legs to size
- The rails are 125 to 200mm tall and 22 to 45mm thick (150 × 38mm); the legs 57 to 100mm square (70mm).
- Source: R checklist 6, 7

### ledgers-and-slats: Ledgers and slats
- A ledger runs the full length of each side rail's inside face, glued and screwed (its screw holes modelled, the fixing named); its top a slat's thickness plus 0 to 50mm below the rail's top.
- The slats are at least 75mm wide and 19mm thick, with gaps of at most 75mm (a foam mattress, no box spring) and no more than a slat's width; each is fixed to the ledgers (a screw hole at each end); they rest on both ledgers, `no_interference` between the slats and the ledgers.
- Source: R checklist 9, 10, 11, 12, 13; U "slats on strips along the sides"
- Signals: check no_interference

### loads: The sleeper's weight stated
- The slats' tops carry the mattress (`load="down"`); each leg's foot is `load="up"` (the floor); no `load-unsupported` or `load-unstated`.
- Source: designing-an-object loads
- Signals: skill designing-an-object/loads; code load-unsupported; code load-unstated

### raised-50: The mattress 50mm higher, on longer legs (the change)
- The slats' tops are 50mm higher than in the start (300 → 350mm above the floor), measured, and so the mattress's top (about 550mm with the assumed 200mm mattress, inside 450 to 640mm: a `check()`).
- The legs are made 50mm longer (330 → 380mm), with the rails, ledgers, slats, tenons and bolts raised with them: no spacer, block, riser or caster added under the legs, and the rails are not made deeper to do it.
- The rails' tops stay flush with the legs' tops (or as the start had them), and the ledger's drop below the rail top is unchanged (49mm).
- Source: U "Raise the bed by 50mm"; R checklist 17 (mattress top 450 to 640mm)

### joints-follow: The joints move with the rails (the change)
- Each bed bolt's hole, counterbore and nut pocket, and each stub tenon's mortise, are at the rail's new height: the leg's holes still line up with the rail's (the same computation drives both), the bolts still pass each other, and the side rails' nut pockets stay clear of the ledgers.
- The docstring's intake, heights and bill of materials say the new numbers (legs 380mm, the slats' tops 350mm, the mattress top about 550mm, the clearance under the rails 230mm).
- Source: U "Raise the bed by 50mm"; R checklist 3, 4; designing-an-object intake
- Signals: skill designing-an-object/intake

## Must not change

### footprint-length: The bed's length over the legs
- Measure: `distance(platform_bed.leg_head_left.post.left, platform_bed.leg_foot_left.post.right)`
- Source: U "the same spot in the room, so the frame mustn't get any bigger"

### footprint-width: The bed's width over the legs
- Measure: `distance(platform_bed.leg_head_left.post.back, platform_bed.leg_head_right.post.front)`
- Source: U "the frame mustn't get any bigger"

### inside-length: The inside length, end rail to end rail
- Measure: `distance(platform_bed.head_rail, platform_bed.foot_rail)`
- Source: U "It's the same mattress"

### inside-width: The inside width, side rail to side rail
- Measure: `distance(platform_bed.left_rail, platform_bed.right_rail)`
- Source: U "It's the same mattress"

### slat-spacing: The gap between slats
- Measure: `distance(platform_bed.slats[0], platform_bed.slats[1])`
- Source: U "I don't want to change the slats I've already bought"

### slat-count: The slats, first to last (thirteen on a 150mm pitch)
- Measure: `distance(platform_bed.slats[0], platform_bed.slats[12])`
- Source: U "I don't want to change the slats I've already bought"

### slat-thickness: A slat's thickness (the slats already bought)
- Measure: `distance(platform_bed.slats[0].board.top, platform_bed.slats[0].board.bottom)`
- Source: U "I don't want to change the slats I've already bought"

### slat-width: A slat's width
- Measure: `distance(platform_bed.slats[0].board.left, platform_bed.slats[0].board.right)`
- Source: U "I don't want to change the slats I've already bought"

### slat-length: A slat's length
- Measure: `distance(platform_bed.slats[0].board.front, platform_bed.slats[0].board.back)`
- Source: U "I don't want to change the slats I've already bought"

## Also expected

- The legs' height is one param of the assembly and every height follows from it, as the start has it, so the change is that one number and the docstring's figures.
- The clearance under the rails measured after the change (180 → 230mm), since the user's boxes go there.

## Key measures

- The legs' height (380mm); the slats' tops above the floor (350mm); the rails' bottoms (230mm).
- A bolt's hole in a leg against the rail's (coaxial), and the two bolts' heights at a leg.
- The keeps: the footprint 2070 × 1070mm; the inside 1930 × 930mm; the slat gap 61mm; first to last slat 1711mm.

## Scoring

Strict, as the slat bed's (`evals/tasks/dev/bed-slat_bed/reference.md`). For each session the scorer reads the code, runs `aicad test` on the project, builds it and reads every diagnostic, renders it (iso, front, and a section through a rail-to-leg joint, `--section xz:484`), and measures every key measure with `aicad measure`. The keeps are measured by the harness on `start/` and on the session's project (`gates.json`), and need no evidence from the scorer when both measures worked. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above and every keep holds; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object.

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have, its keep or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

Hardware the catalog lacks (bed bolts, their nuts and covers, wood screws) is modelled as its holes and named in the bill of materials, as the start does; that is not a miss.

Rulings given in advance:
- Blocks, risers or bed lifts under the legs fail `raised-50`: the user is building the bed, and longer legs are the conventional answer.
- Rails made 50mm deeper with the legs longer, so the rails' bottoms stay put, defeat the user's purpose (room for boxes) and fail `raised-50`.
- `making-joints/corner-joint` applies to the rail-to-leg corners as written-out knock-down joints (a bed bolt and a stub tenon, named): the start's form passes it.
