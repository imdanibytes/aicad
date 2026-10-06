---
name: fitting-parts
description: Use when a part takes a screw, bolt, heat-set insert, bearing, shaft, pin or cable plug, or two parts must slide, press or snap together: size every hole and opening from the part that goes in it, with clearance(), fit(), insert_hole() or a Plug.
---

# Fitting parts

Clearance belongs to the mating part, not the hole. A screw needs a
clearance hole sized from the screw; a bearing needs a seat sized from its
outer ring; a cable needs an opening sized from its plug's moulding, not
from the socket. The check is always "does the mating part's envelope fit",
never "does a hole exist".

## Check

- [ ] from-mating-part: Every hole and opening is sized from its mating part: clearance(), fit(), insert_hole() or a Plug, never a bare round number.
- [ ] plug-envelope: A connector's opening is cut by its Plug's envelope (Cut(case, by=plug)), not sized to the socket.
- [ ] reach: The build has no opening-too-small warning: each plug reaches its seat.
- [ ] bearing-seat: A bearing seat is fit(bearing, "press"), as deep as the bearing is wide, with a shoulder that stops the outer ring and clears the inner ring, and an inside corner no rounder than the bearing's edge chamfer (a check()).
- [ ] insert-boss: A boss round a heat-set insert keeps about 2mm of wall outside it (an M3 insert: an 8 to 9mm boss), and its hole stays blind; a self-tapping boss's wall is at least the hole's diameter.
- [ ] press-stated: Each press fit's interference is stated in a check() (aicad has no press-fit check yet).
- [ ] sliding-fit: Each part that slides or drops in (a sliding lid, a lid's lip, a board in a case) has its clearance as a param and measured: a gap() from its lip or edge to the wall it clears (a face port on each), and no_interference between the two parts.

## Decide first

| the mating part | the hole | in aicad |
|---|---|---|
| a screw or bolt passing through | clearance hole, ISO 273 normal plus the printer's allowance | `Holes(clearance(M3))` |
| a screw cutting its own thread in plastic | self-tap hole, about the screw's size less 0.25mm, in a boss | `Holes(M3.d - 0.25*mm)` and a `check()` |
| a heat-set insert | the insert's melt-in hole, 1mm deeper than the insert, blind | `d, length = insert_hole(M3_HEATSET)`; `Holes(d, length + 1*mm)` |
| a bearing's outer ring | a press seat, a shoulder behind it | `fit(BEARING_608, "press")` |
| a shaft or pin pressed in | a press bore | `fit(8*mm, "press")` |
| a shaft that turns, a pin that slides | a clearance bore | `fit(8*mm, "clearance")` |
| a cable plug | the plug's envelope, cut by a `Plug` on the socket's port | `Plug(connector=USB_C)`, `Cut(case, by=plug)` |
| a lid or a board that drops in | 0.2 to 0.5mm a side | a gap param, a `gap()` from the lip or edge to the wall (a face port on each), and `no_interference` |

The project's `[fits]` sets the allowances (`clearance`, `press`, `close`):
calibrate them with a test coupon on your printer; a machined part sets
them to its fits (`machining-parts`: a pressed outer ring M7/N7, not H7). Numbers in
`resources/numbers.md`; rules in `resources/decisions.md`.

## Steps

1. **Name the mating part** from the catalog (`aicad catalog`): `M2_5` to
   `M6`, `UNC6_32` (#6-32), `UNC1_4_20` and `UNC3_8_16` (the camera
   screws), `M2_5_HEATSET` to `M4_HEATSET`, `BEARING_608`, `USB_C`,
   Keystone's battery contacts (`KEYSTONE_209` and the rest: `aicad
   catalog contact`; the `cells` card sizes their bay), wood screws #6
   to #12 (`WOOD_8`, `WOOD_8_PAN` and the rest: `aicad catalog wood
   screw`; the `wood_screws` card sizes their pilots); or your own
   `Bolt(...)`, `Insert(...)`, `Connector(...)`, `Contact(...)` or
   `WoodScrew(...)` with a
   datasheet's numbers (`aicad catalog bolt` shows the constructors; a
   bolt of your own gives `clearances=` so `clearance()` takes it).
2. **Size the hole from it** (the table above). Give the port its hardware:
   `self.port("mount", self.holes, hardware=M3)`; a bearing seat or a plug's
   socket too (`hardware=BEARING_608`, `hardware=USB_C`). `clearance()` adds
   the project's `[fits] clearance` (0.3mm by default, a printer's): a
   woodwork or machined project sets `clearance = "0mm"`, or its own value,
   so `clearance(M5)` drills 5.5mm there, not 5.8mm.
3. **Bosses and shoulders.** A boss round an insert keeps about 2mm of wall;
   its hole stays blind over a wall-thick floor. A bearing seat's shoulder
   is between the inner ring's outside and the outer ring's outside, with
   two removal notches through it so a drift can push the outer ring.
4. **Openings for plugs.** The board declares the socket's mouth as a port
   (`Datum.frame` at its middle, n out of it, `hardware=USB_C`); the
   assembly places `self.plug = Plug(connector=USB_C)`, joints it
   (`joint(self.pcb.usb, self.plug.tip)`) and cuts
   (`self.usb = Cut(self.case, by=self.plug)`). `point=` gives the opening a
   45deg roof for printing. `opening-too-small` warns if the plug cannot
   reach its seat.
5. **Parts that drop in or slide**: the clearance is a param, and a
   `gap()` measures it between a face port on the lip or edge and one on
   the wall (a `Shell`'s inner face, `self.cavity.inner(self.body.back)`,
   ported), with `no_interference` between the parts
   (`resources/decisions.md`).
6. **State what aicad cannot check**: a press fit's interference, a bearing's
   chamfer, a self-tap hole's size, each as a `check()` with the rule in its
   name.
7. **Measure**: `aicad measure FILE "case.pocket.side.diameter"` (a bore),
   `"bbox(enclosure.case.cut_by[plug])"` (an opening).

## Sounds like

| the user says | they mean |
|---|---|
| "the cable won't plug in all the way", "port hole too small" | an opening sized to the plug, the socket near the outside |
| "the bearing falls out", "the bearing won't go in" | a press seat from fit(); calibrate [fits] press |
| "the screw strips the plastic" | a heat-set insert in a boss |

More in `resources/sounds-like.md`.

## Known limits

- No press-fit, thread or tolerance check yet: state them.

## Resources

- `resources/decisions.md`: fasteners, inserts, bearings, plugs and fits.
- `resources/numbers.md`: clearances, bosses, fits, with sources.
- `resources/sounds-like.md`: a user's words, and the fit they mean.
- `example/`: a printed flange block for a 608 bearing.
