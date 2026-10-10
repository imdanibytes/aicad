---
name: fitting-parts
description: Use when a part takes a screw, bolt, heat-set insert, bearing, shaft, pin or cable plug, or two parts must slide, press or snap together: size every hole and opening from the part that goes in it, with a hole spec (hole.clearance, hole.insert, hole.pilot, hole.bore, hole.panel), clearance(), fit() or a Plug.
---

# Fitting parts

Clearance belongs to the mating part, not the hole. A screw needs a
clearance hole sized from the screw; a bearing needs a seat sized from its
outer ring; a cable needs an opening sized from its plug's moulding, not
from the socket. The check is always "does the mating part's envelope fit",
never "does a hole exist".

## Check

- [ ] from-mating-part: Every hole and opening is sized from its mating part: a hole spec (hole.clearance, hole.insert, hole.pilot, hole.bore, hole.panel; aicad help holes), clearance(), fit() or a Plug, never a bare round number.
- [ ] plug-envelope: A connector's opening is cut by its Plug's envelope (Cut(case, by=plug)), not sized to the socket.
- [ ] reach: The build has no opening-too-small warning: each plug reaches its seat.
- [ ] bearing-seat: A printed bearing seat is hole.bore(bearing, fit="press") (a 608: 22.1mm, never under the ring, so no_interference holds), as deep as the bearing is wide, with a shoulder that stops the outer ring and clears the inner ring, and an inside corner no rounder than the bearing's edge chamfer (a check()); fit(bearing, "press") is the old helper, for a machined seat or a seat drawn at an explicit [fits] press, its modelled interference declared with no_interference(allow=).
- [ ] insert-boss: A boss round a heat-set insert passes its hole's insert wall check (hole.insert: the insert's min wall, an M3's 1.6mm, so an 8mm boss), and its hole stays blind; a pilot's boss passes its pilot wall check (0.5·d).
- [ ] press-stated: Each printed press fit is hole.bore(..., fit="press"), never smaller than the part pressed in, so no_interference holds; a modelled overlap (a machined fit, a seat sized with fit()) is declared with no_interference(a, b, allow=...).
- [ ] sliding-fit: Each part that slides or drops in (a sliding lid, a lid's lip, a board in a case) has its clearance as a param and measured: a gap() from its lip or edge to the wall it clears (a face port on each), and no_interference between the two parts.

## Decide first

| the mating part | the hole | in aicad |
|---|---|---|
| a screw or bolt passing through | clearance hole, ISO 273 normal, plus [fits] hole when printed | `Holes(hole.clearance(M3))` |
| a flat head flush (countersunk) | its own cone (ISO 10642: 90deg), 0.2mm below the surface | `Holes(hole.clearance(M3_FLAT, seat="countersink"))` |
| a socket head below the surface | a DIN 974-1 counterbore, the head + 0.2mm deep | `Holes(hole.clearance(M3, seat="counterbore"))` |
| a screw forming or cutting its own thread in plastic | a pilot: 0.8·d (thread-forming), the tap drill + 0.1mm (a machine screw), in a boss | `Holes(hole.pilot(M3, kind="forming"), depth)` |
| a heat-set insert | the insert's hole, 1mm deeper than the insert, blind | `Holes(hole.insert(M3_HEATSET))` |
| a screw into a printed thread, M6 and up (M8 and up to raise [fits] thread past 0.2mm) | a modelled thread, [fits] thread a side | `Holes(hole.tapped(thread.metric("M8")))`, and `threads_mate` against the screw's `Thread` |
| a bearing's outer ring | a press seat, a shoulder behind it | printed: `Holes(hole.bore(BEARING_608, fit="press"), depth=BEARING_608.width)`; machined: `fit(BEARING_608, "press")` and `no_interference(allow=)` |
| a nut held in the part | a hex pocket, ISO 4032's nut + [fits] nut, the screw's bore through | `Holes(hole.nut_trap(M3))`, `screw_fits(..., into=...)` |
| a linear bearing (LM8UU) | a press pocket with a lip at its far end | `Holes(hole.bore(LM8UU, fit="press", shoulder=True))` |
| a shaft or pin pressed in | a press bore, printed 0.1mm over | `hole.bore(8*mm, fit="press")` |
| a shaft that turns, a pin that slides | a slide bore | `hole.bore(8*mm, fit="slide")` |
| a pin or shaft through several walls (a fork, a clevis, a housing's two bearing walls) | one bore the full span: a spec hole with no depth stops at the first wall (the build's `hole-stops-at-wall` note gives the span) | `Holes(hole.bore(8*mm, fit="slide"), depth=span)`, or one hole per wall's face |
| a D-shaft (a knob) | a D-bore, flat and round both | `hole.bore(D_SHAFT_6)` |
| a panel-mount jack or connector | its maker's hole and flat | `hole.panel(PANEL_M8)` |
| a cable plug | the plug's envelope, cut by a `Plug` on the socket's port | `Plug(connector=USB_C)`, `Cut(case, by=plug)` |
| a lid or a board that drops in | 0.2 to 0.5mm a side | a gap param, a `gap()` from the lip or edge to the wall (a face port on each), and `no_interference` |

The project's `[fits]` sets the allowances (`hole`, `clearance`, `press`, `close`):
calibrate them with a test coupon on your printer; a machined part sets
them to its fits (`machining-parts`: a pressed outer ring M7/N7, not H7). Numbers in
`resources/numbers.md`; rules in `resources/decisions.md`.

## Steps

1. **Name the mating part** from the catalog (`aicad catalog`): `M2_5` to
   `M6`, `UNC6_32` (#6-32), `UNC1_4_20` and `UNC3_8_16` (the camera
   screws), the flat heads `M3_FLAT` to `M6_FLAT`, `M2_5_HEATSET` to
   `M4_HEATSET`, `BEARING_608`, `USB_C`, the shafts `D_SHAFT_6` and
   `SHAFT_1_4`, the panel parts `PANEL_M8`, `PANEL_M12` and `JACK_712A`,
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
   socket too (`hardware=BEARING_608`, `hardware=USB_C`). A hole spec takes
   the part's process: printed, `[fits] hole` (0.2mm) is added (a bore takes
   its fit's own allowance instead, a pilot nothing); drilled or machined,
   the standard's size (`aicad help holes`). `clearance()` adds
   the project's `[fits] clearance` (0.3mm by default, a printer's): a
   woodwork or machined project sets `clearance = "0mm"`, or its own value,
   so `clearance(M5)` drills 5.5mm there, not 5.8mm.
3. **Bosses and shoulders.** A boss leaves the insert's min_wall round its
   hole (M3: 1.6mm, so an 8mm boss); its hole stays blind over a wall-thick
   floor. A bearing seat's shoulder
   is between the inner ring's outside and the outer ring's outside, with
   two removal notches through it so a drift can push the outer ring.
   `hole.insert` and `hole.pilot` check their own walls.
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
6. **State what aicad cannot check**: a bearing's chamfer, as a `check()`
   with the rule in its name; a screw's length is
   `screw_fits(screw, length, through=, into=)`.
7. **Measure**: `aicad measure FILE "case.pocket.side.diameter"` (a bore),
   `"bbox(enclosure.case.cut_by[plug])"` (an opening).

## Sounds like

| the user says | they mean |
|---|---|
| "the cable won't plug in all the way", "port hole too small" | an opening sized to the plug, the socket near the outside |
| "the bearing falls out", "the bearing won't go in" | a printed press seat, hole.bore(bearing, fit="press") (0.1mm over the ring); machined, fit(bearing, "press") with [fits] press |
| "the screw strips the plastic" | a heat-set insert in a boss |

More in `resources/sounds-like.md`.

## Known limits

- A machined thread is cosmetic unless `hole.tapped(..., modelled=True)`; its tolerance class is named, not checked (`aicad help threads`).

## Resources

- `resources/decisions.md`: fasteners, inserts, bearings, plugs and fits.
- `resources/numbers.md`: clearances, bosses, fits, with sources.
- `resources/sounds-like.md`: a user's words, and the fit they mean.
- `example/`: a printed flange block for a 608 bearing.
