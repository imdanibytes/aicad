# Conventions: a printed screwdriver holder for a standard pegboard

Date: 2026-10-04
Purpose: the held-out task `pegboard_holder`'s research: how the standard pegboard is dimensioned, how hooks and accessories engage it and stay on it, and how a screwdriver rack is conventionally laid out, so the reference's must-haves rest on sources and not on memory. Never shown to an agent.

Method: web search and page reads of pegboard makers' specifications (Wall Control, Wallwerx, Diamond Life), the perforated-hardboard article and its specification table, a pegboard-hook patent, an OpenSCAD pegboard-accessory library, 3D-printing guides for pegboard accessories, woodworking screwdriver-rack articles and a woodworking forum thread on hooks that come out; plus section 7 of `docs/superpowers/research/2026-10-01-construction-conventions.md` (functional printed parts), cited as R §7. Printables, MakerWorld and the Woodworking Talk and Lowe's pages refused the fetch tool, so their content is not used. Claims backed by only one source are marked **(single source)**. 1in = 25.4mm.

---

## The board

| What | Value | Source |
|---|---|---|
| Hole diameter | 1/4in (6.35mm, "6.4mm"); some boards 9/32in (7.1mm); the small-hole boards 1/8 to 3/16in | perforated hardboard (Wikipedia table); Wallwerx; Diamond Life |
| Hole spacing | 1in (25.4mm) centres, both ways | perforated hardboard; Wallwerx; Diamond Life |
| Board thickness | 1/8in (3.2mm) or 1/4in (6.4mm) for inch boards; 3/16in (4.8mm) is common in stores; heavier boards to 3/4in | perforated hardboard; Thingiverse "Customizable Pegboard Things" (3/16in default; from the search result's summary, the page itself was not read); Wallwerx |
| Gap behind the board | set off the wall so hooks can enter: 5/8in spacers (Diamond Life), a 3/4in formed flange (Wall Control), 1 × 2in furring strips (Wallwerx) | those makers |
| Metric boards | 25mm centres, 6mm holes, 4 or 6mm thick (not this user's) | perforated hardboard |

The user's board is "the usual kind with quarter-inch holes an inch apart": 6.35mm holes on a 25.4mm grid. Its thickness was not given: a hook made for 1/4in board also hooks behind a thinner one, while one made for 1/8in board will not pass a 1/4in one.

## Conventional structure

- **A two-point hook.** A pegboard hook is a wire with an **upper elbow** that passes through a hole and turns (down) behind the board, a shank lying against the board's face, and a **lower finger** pushed straight into a hole below. The load on the hook pulls the elbow against the back of the board and pushes the finger and shank against the front, so the hook is held by leverage (US patent 4,941,632, background; Pegmixer's "upper" arched hook and 5mm "lower" straight peg).
- **Accessories** (holders, shelves, bins) carry two or more such hooks across the grid, so they cannot twist, with their pegs on grid points: multiples of 25.4mm apart, sideways and up (Pegmixer spacing 25.4mm; perforated-hardboard table).
- **A screwdriver rack** is a shelf with a row of holes: the shaft drops through, and the handle rests on the shelf's top (30-Minute Woodshop; HouseCalls; I Build It). Wide flat-blade tips are let through by widening a hole into a slot (I Build It), or the holes are opened to the front edge so a tool drops in from the front (HouseCalls: "cut out material between holes and edge of board").
- **The holder stays on when a tool is pulled.** Gravity alone holds a plain hook (perforated hardboard: "support themselves with gravity alone"), so lifting the tool lifts the hook out with it, the commonest complaint (Wall Control: "the hook comes out with the tool"; Festool Owners Group thread; FOXNGEAR: hooks on friction alone fall out). The fixes the trade uses:
  - a locking clip or tab behind or on the board (FOXNGEAR; US patent 4,941,632, a retaining clip);
  - a screw through the accessory and the board (Talon hooks, 6-32 machine screws, Festool Owners Group thread);
  - a double offset or two deliberate motions to engage and disengage (Wall Control; on a round-hole hardboard it works as long as a straight lift cannot release it, which the geometry must show);
  - for printed accessories, a flared "locking peg" that compresses through the hole and expands behind it (Snapmaker).

## Choices and decision rules

- **Which lock:** a printed snap (flared peg or latch behind the board) needs no hardware but must flex in the print's layers (R §7: snap beams flex parallel to the bed, in PETG or nylon); a screw and nut, or a zip tie through the board, needs hardware but cannot let go. Either is a stated lock; friction alone is not.
- **Holes or front slots:** closed holes are simplest when every tip passes the hole; front-open slots (keyholes) let wide tips and quick drops through, at the cost of a weaker shelf edge.
- **One row or staggered:** a straight row is easy to read; a staggered (zigzag) double row puts handles closer and keeps the rack short (Funky Junk: 2in spacing in a double-row zigzag).
- **Print orientation:** a hook or bracket prints on its side, so the hook's bend lies in the layers (R §7; Snapmaker: "print your hooks lying flat on their side"); a hook stood upright snaps along a layer. Printed on its side, round holes through an upright wall need a pointed or teardrop top above about 5mm (designing-for-fdm).
- **Material:** PETG for load and slight flex before breaking (Snapmaker); PLA creeps under constant load (R §7).

## Rules of thumb

- Grid: every peg on a 25.4mm grid point; at least two upper hooks for an accessory wider than one hole (Pegmixer; US 4,941,632).
- Printed peg: about 0.9 × the hole, about 5.7mm in a 6.35mm hole (Pegmixer's default `hole_d` tolerance multiplier 0.9) **(single source)**.
- The elbow reaches behind a 1/4in (6.4mm) board, and the part behind the board stays within the gap behind it: about 5/8in (15.9mm) is the least the makers give (Diamond Life).
- Lower peg about 5mm long (Pegmixer default) **(single source)**, one or more rows below the hooks; farther down gives more leverage.
- Spacing of hand tools: at least 2in between hook centres (FOXNGEAR); 2in clears screwdriver handles in a zigzag double row (Funky Junk). Each is **(single source)** for its number.
- Rack holes: drilled to suit each shaft, with a handle-nesting counterbore above (30-Minute Woodshop: 3/4in counterbores 3/4in deep; HouseCalls).
- Printed hooks: inside corners on the load path filleted 1mm or more; walls (perimeters) before infill (R §7).

## Common beginner mistakes

- Hooks or pegs not on the 1in grid, so the accessory cannot be hung, or hangs by one hook and twists.
- Only an upper hook, no lower peg: the accessory swings and lifts out.
- No lock, so the holder comes off with the tool (Wall Control; Festool Owners Group).
- A hook sized for 1/8in board that will not pass behind a 1/4in board, or one so long behind the board that it hits the wall.
- Hooks printed standing up, snapping at the layer where the hook leaves the plate (Snapmaker; R §7).
- Holes too small for the tool's tip, or holes so close that the handles touch.

## Checklist

- [ ] At least two upper hooks, each on a 25.4mm grid point, each a peg about 5.7mm across (passes a 6.35mm hole) with an elbow that turns down behind a 6.4mm board and stays within about 15mm behind its front face.
- [ ] At least one lower peg one or more grid rows (25.4mm multiples) below the hooks, bearing in a hole.
- [ ] A lock against lifting: a snap, a flared peg, a screw and nut, or a clip, not friction.
- [ ] One hole or slot per tool (six here), each passing the largest shaft (8mm) and its tip, and smaller than the handle (30mm) so the handle rests on the shelf.
- [ ] Handles do not touch: centre distances at least the handle's diameter plus finger room.
- [ ] The hooks' bends lie in the print's layers (printed on its side), or the hooks are separate parts printed that way.
- [ ] Inside corners at the hooks' roots and the shelf's root are filleted 1mm or more.
- [ ] The part fits the printer's bed as modelled.

## How people ask

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "the hook comes out with the tool", "pegboard hooks keep falling out" | no lock | a lock: clip, screw, snap or flared peg (Wall Control; FOXNGEAR; Festool Owners Group) |
| "which pegboard hooks fit my board", "1/8 or 1/4 hooks" | hole and thickness | 1/4in holes on 1in centres; hooks for the thicker board (perforated hardboard; Diamond Life) |
| "my printed hook snapped off" | print orientation | print the hook on its side (Snapmaker; R §7) |
| "screwdriver rack spacing", "handles bump each other" | spacing | about 2in centres, or a zigzag (Funky Junk; FOXNGEAR) |
| "flat screwdriver won't fit through the hole" | tip wider than shaft | widen to a slot, or open to the front (I Build It; HouseCalls) |

## Sources

- Perforated hardboard (specification table: 1/4in holes, 1in centres, 1/8 or 1/4in thick; hooks held by gravity): https://en.wikipedia.org/wiki/Perforated_hardboard
- Pegboard (Peg-Board trade name; peg hooks): https://en.wikipedia.org/wiki/Pegboard
- Wallwerx, "These are standard pegboard specifications": https://www.wallwerx.com/blogs/blog-1/these-are-standard-pegboard-specifications
- Diamond Life, PegBoard HB (1/4in thick, 9/32in holes on 1in centres, 5/8in spacers): https://diamondlifegear.com/hardboard-pegboard.html
- Wall Control, pegboard how-to and FAQ (double offset; 3/4in flange; "the hook comes out with the tool"): https://www.wallcontrol.com/pegboard-how-to
- US patent 4,941,632, "Pegboard hook retaining clip" (hook structure; hooks loosen as holes wear): https://patents.google.com/patent/US4941632
- Pegmixer, an OpenSCAD pegboard-accessory library (25.4mm spacing, 6.35mm hole, 6.35mm board, 0.9 peg tolerance, upper hook and 5mm lower peg): https://github.com/stockholmux/pegmixer
- Snapmaker, "3D Printed Pegboard Accessories" (print hooks on their side; PETG; locking pegs): https://blog.snapmaker.com/blog/3d-printed-pegboard-accessories/
- FOXNGEAR, "Best Pegboard Hooks" (locking tabs, bent-back tips, dual pegs; 2in between hand tools): https://www.foxngear.com/blogs/blog/best-pegboard-hooks-for-garage-organization-2026
- Festool Owners Group, "A better pegboard hook" (hooks coming off when an item is removed; screw-anchored hooks): https://festoolownersgroup.com/threads/a-better-pegboard-hook.26084/
- Thingiverse, "Customizable Pegboard Things" (1/4in holes, 1in spacing, 3/16in board by default; search-result summary only): https://www.thingiverse.com/thing:4313382
- 30-Minute Woodshop, "DIY Screwdriver Rack" (counterbored holes): https://30minutewoodshop.com/diy-screwdriver-rack-to-easily-organize-your-tools/
- Funky Junk Interiors, "Easy DIY wood screwdriver organizer" (2in spacing, zigzag double row): https://www.funkyjunkinteriors.net/diy-wood-screwdriver-organizer/
- I Build It, "Easy To Make Screwdriver Rack" (holes per shaft, widened to slots for flat tips): https://ibuildit.ca/projects/easy-make-screwdriver-rack/
- HouseCalls DIY, "How to Make the Ideal Screwdriver Rack" (handle-nesting holes, shaft holes, slots to the edge): https://housecallsdiy.com/projects/how-to-make-the-ideal-screwdriver-rack
- `docs/superpowers/research/2026-10-01-construction-conventions.md` §7 (functional printed parts), cited as R §7.
