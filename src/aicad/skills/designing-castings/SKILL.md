---
name: designing-castings
description: Use when a part is sand cast (process cast), in iron, aluminium or bronze, from a machine foot, a bracket or a housing to a manifold: choose the pull and the parting first, draft every wall, keep one wall thickness and taper between sections, round every edge the sand forms, rib or crown a flat slab, name what is machined and what a core forms, then render it and judge it against a checklist until it looks poured rather than sawn.
---

# Designing castings

A casting is metal that ran into a hole in sand. The pattern that made the
hole had to draw out of it, so walls lean and one line runs round the part
where the halves met. The metal cooled from the outside in, so it has one
wall thickness, no thick lump beside a thin web, and no sharp inside
corner. Sand holds no crisp edge, so only a machined face has one. A cast
part drawn as boxes passes few of these, and it looks wrong before it is
wrong.

## Check

- [ ] pull: The docstring names the pull direction and where the mould parts (pull_direction on the class, or mould = Mould.two_plate(pull, parting=...)), chosen so that few faces need a core.
- [ ] draft: Every wall the sand forms leans at least 1deg from the pull, 2deg where there is room (typical); cast-draft is clean.
- [ ] walls: The part has one main wall, stated as a param and at least the metal's least (grey iron 4mm, typical); cast-thin-wall is clean.
- [ ] sections: A wall that must grow by more than 2 to 1 grows through a wedge no steeper than 1 in 4; no lump stands straight on a thin web.
- [ ] inside-corners: Every inside corner is filleted, about the wall's thickness and 3mm at least (typical), a boss's and a rib's root too.
- [ ] outside-edges: Every outside edge the sand forms is rounded, about half the wall (typical), except the parting line's; the part uses about three radii in all.
- [ ] slabs: No flat wall is clear for more than about 20 times its thickness (typical) without a rib or a crown.
- [ ] machined: Every face another part bears on, and every bore, is named by self.machined(...); nothing else is; a machined face stands proud of the cast one round it (a pad, a boss), so the cutter stops in air.
- [ ] cores: Each hollow the pattern cannot draw is named by self.cored(..., core="..."), with the hole its sand comes out by.
- [ ] look: The part was rendered from iso, front, and from below, compared with the table in Steps, and changed until every row was right; cast-look is clean, or allowed with a reason.

## Steps

1. **Pull and parting**: stand the part as it lies in the sand. The widest
   section is the parting line; everything narrows away from it.
2. **The main wall**: one thickness, a param. Draw the shape as walls and
   ribs, not as a block with pockets.
3. **The body**: `Extrude(..., taper=2 * deg)` narrows away from the parting;
   `Skin` or `Loft` for a shape that flows; `Draft(faces, 2 * deg, neutral=...)`
   where a taper does not reach.
4. **Pads and bosses** a few millimetres proud, for what is machined:
   `self.machined(self.pad.end)`. Holes are drilled after, without a mark.
5. **Rounds last**: the inside corners (`Fillet(r, edges_between=(a, b))`),
   then the outside edges (`Fillet(r / 2, edges_of=...)`).
6. **Build** it and clear the cast lints. An `allow()` names one feature and
   the foundry's reason, never the whole part.
7. **Render and judge**: `aicad render part.py --views iso,front,from+x-y-z`.
   Look at the pictures and answer each row; change the part and render
   again until each is right.

| look at | right | wrong |
|---|---|---|
| the outline | it narrows from the parting line both ways | upright sides, a sawn block |
| the edges | soft all round, crisp only where machined | every edge a hairline |
| where walls meet | they flow into each other | one box pushed into another |
| the flat faces | broken by a rib, a crown or a pad | a bare plate |
| the thickness | the same all over, seen in `--section xz` | a thick lump on a thin wall |
| pads and bosses | proud, round, few sizes | flush, or a hole in a bare wall |
| the whole | someone would guess it was poured | someone would guess it was cut from bar |

## Sounds like

| the user says | they mean |
|---|---|
| "it looks like boxes", "make it look cast" | round the edges, one wall, ribs, pads proud |
| "like an old machine" | generous radii, a drafted body, a ribbed web |

More in `resources/sounds-like.md`.

## What aicad does not check

Where the metal is fed from, the risers, gas and shrinkage inside a thick
section, and whether a core can be held: name them for the foundry. aicad's
lints read the body; the look is yours to judge from the renders.

## Resources

- `resources/decisions.md`: the parting, walls and ribs, pads, cores, the look.
- `resources/numbers.md`: draft, walls, radii and sections, with sources.
- `resources/sounds-like.md`: a user's words, and the rule they mean.
- `example/`: a cast iron machine foot, its base and its seat machined.
