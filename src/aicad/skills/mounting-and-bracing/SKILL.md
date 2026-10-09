---
name: mounting-and-bracing
description: Use when an object carries a load or hangs on a wall, such as a shelf bracket, a hook, a hanger, a wall-hung cabinet or rack, or any printed part under load: which way up it goes, where the brace and the fixings go, and how to state the load so aicad's lints can check it.
---

# Mounting and bracing

The load decides the design. A shelf bracket is a right-angled triangle
**below** the shelf: a leg screwed flat to the wall, a flat arm the shelf
rests on, and a brace in the space under the arm. The shelf never rests on
the brace, and the triangle is never above the shelf. State the load on the
port it acts on, and the lints check the rest.

## Check

- [ ] load-stated: Every port where the object carries something or is carried states load= in its own axes, pointing into the face (the force the mating part puts on it): "down" on a face something rests on (an arm's top), "up" on a face held against a wall or the underside of a part that rests on something; each on a face that really bears there (no load-unsupported warning). A load is read in its part's own axes, so a part mounted upside down still passes: in the assembly, restate the load on a port forwarding the part's (self.port("shelf", self.bracket.shelf, load="down")), in the assembly's axes, to check how it is mounted.
- [ ] arm-under-shelf: A bracket's or hook's arm carries the shelf or the hung thing on its flat top face, which is the loaded port; nothing stands on that face (no port-obstructed, no load-on-brace).
- [ ] brace-below: A braced bracket's brace or gusset is below the arm and meets it at half the arm's length or more from the wall (a check()).
- [ ] arm-length: A shelf bracket's arm is 2/3 to 3/4 of the shelf's depth (typical; a check()).
- [ ] wall-fixing: A wall-mounted object's fixings: two or more in its wall leg or plate, the top one within 15mm of the arm's top (typical) or as high as its head's clearance allows (that wins); into studs, or the anchors named for plasterboard.
- [ ] shelf-fixing: A shelf bracket's shelf is fixed to its arm (screw holes up through the arm, or a named clip).
- [ ] hanging: A wall-hung cabinet or rack hangs on a French cleat or a hanging rail, not on screws through a thin back. A cleat's wall strip is low at the wall and high at the front, bevelled 45deg (its rise equal to its thickness); its wall face is the loaded port (load="up") and the cabinet strip's flat face on the cabinet is (load="down"); neither 45deg bevel is loaded (a port there for a gap() is fine; a loaded one needs allow("load-on-brace", on=port, reason=...)).
- [ ] print-orientation: An FDM-printed bracket or hook lies on its side, its load along the layers: no load-across-layers warning. An SLS or MJF part is near-isotropic: the service decides its orientation (say so).

## Decide first

| the object | the convention |
|---|---|
| a shelf bracket | leg on the wall, arm under the shelf, brace below the arm at about 45deg |
| a shelf deeper than about 150mm, or loaded beyond light decor | a brace or gusset; a bare L is not enough |
| a printed bracket | a solid gusset web, not a slim strut; printed on its side; PETG or better, not PLA |
| a metal L, narrow shelf, heavy load | the long leg along the shelf |
| a hook or hanger | a wall plate, an arm with a flat seat, a lip at its tip; printed on its side |
| a cabinet, rack or shelf unit on a wall | a French cleat (two 45deg strips: the wall strip low at the wall, high at the front, its bevel up and toward the wall) or a hanging rail, into studs |
| a French cleat's ports | the wall strip's wall face `load="up"`, the cabinet strip's flat face on the cabinet `load="down"`; no port on either bevel |
| fixings | into studs; two or more screws per bracket, the top one as high as possible; plasterboard anchors named and rated |

More in `resources/decisions.md`; numbers in `resources/numbers.md`.

## Steps

1. **Say where the load goes**: from the carried thing into the arm's top
   face, through the arm and brace, into the wall leg; the top screw is
   pulled out of the wall, the leg's foot presses against it.
2. **Model it**, in one of two ways:
   - as mounted (z up), saying the way it prints: `print_direction =
     (0, 1, 0)` on its class (lying on its side), or the project's `[fdm]
     print_direction` (the example); then the load is `"down"`;
   - as it prints (lying on its side, its L in x-y), with the load in the
     part's own axes (`"-y"` if +y is up in use: `examples/wall_bracket.py`).
3. **One profile for the L** (`Sketch.path` with `key=` on each edge), so the
   arm's top is its own face: `self.profile.side["top"]`. The brace is a
   second `Extrude` of a triangle in the corner below the arm.
4. **Ports with loads**, each pointing into its face (the force the
   mating part puts on it):
   `self.port("shelf", self.profile.side["top"], load="down")` and the wall
   face `load="up"` (the wall holds it up). A French cleat: the wall strip's
   wall face `load="up"`, the cabinet strip's face on the cabinet
   `load="down"`, the bevels unported (`resources/decisions.md`). The lints then check:
   `port-obstructed` (something stands on the face), `load-on-brace` (the
   load bears on a slope, or pulls the part off the face: upside down),
   `load-across-layers` (a printed part loaded across its layers).
5. **Holes** from `clearance(M4)` through the leg, one near the arm's top,
   one low; the shelf's screws up through the arm. A `check()` for each
   rule aicad does not measure (the arm's length, where the brace meets it,
   the top screw's height).
6. **Render** it as mounted (or the view that shows the profile) and ask:
   is the triangle under the shelf?

## Sounds like

| the user says | they mean |
|---|---|
| "which way do shelf brackets go", "L bracket right way up" | arm under the shelf, brace below |
| "my print snapped along the lines" | print it on its side, load along the layers |
| "the shelf is sagging at the front" | a longer arm (2/3 to 3/4 of the depth) or a brace |

More in `resources/sounds-like.md`.

## What aicad does not check

Stud positions, the screws' and anchors' ratings, bracket spacing along a
shelf and creep are not modelled: state them in the docstring and a
`check()`. Wood screws (#6 to #12) are in the catalog (`WOOD_8`, `aicad
catalog wood screw`) and the `wood_screws` card sizes their holes; there is no
plasterboard anchor or lid stay in the catalog yet (M7a): name the one you
mean in the docstring, and size its hole from a custom `Bolt(...)` with the
maker's numbers (`aicad catalog M4` shows the constructor), never a bare
number. The lints read the loads you state; a port without `load=` is not
checked, and a load on a face nothing bears on (a cleat's wall-side face
loaded "down") is `load-unsupported`. A load is read in its part's own
axes: a bracket mounted upside down in an assembly is not re-checked
unless the assembly restates the load on a forwarding port (its own
`load=`, in the assembly's axes). `load-on-brace` reads flat faces only (a
curved face is not read), and a port whose faces face several ways warns.

## Resources

- `resources/decisions.md`: the structure, the brace, fixings, cleats, printing.
- `resources/numbers.md`: arm length, brace, spacing, fixings, with sources.
- `resources/sounds-like.md`: a user's words, and the convention they mean.
- `example/`: a printed headphone hanger, modelled as mounted, printed on its side.
