# Resin printing

A part cured from liquid resin, layer by layer against a film (SLA, MSLA, DLP), is `process = "sla"`: what aicad reads of it, how to give it your own printer and resins, and what to change when it warns. The full reference is `uv run aicad help resin`. [Back to the guide](README.md)

The part hangs from the build plate. Each layer cures against a film at the bottom of the tray, then peels off it. So a layer's area is the pull of its lift, a hollow open to the film with no vent is a suction cup, and a ceiling needs supports, which a slicer puts inside holes as readily as under the part.

## Your printer and your resins

Both go in `project.toml`. `[sla]` is the printer, and the limits for a resin that gives none of its own. Each resin is a `[materials.<name>]` with the limits it prints to. This is an Elegoo Saturn 2 with Siraya Tech Blu, and the figures under the resin are examples to replace with your own:

```toml project.toml
[project]
process = "sla"
material = "blu"

[sla]
build_volume = ["218.88mm", "123.12mm", "250mm"]
layer_height = "0.05mm"

[materials.blu]
extends = "resin_tough"      # its density: 1.15g/cm³
min_wall = "1.5mm"
bottom_layers = 5
transition_layers = 8         # as your slicer has it
first_layer_bevel = "0.4mm"
max_layer_area = "6000mm2"
```

A resin may give `min_wall`, `max_overhang`, `max_ledge`, `max_bridge`, `max_cup_area`, `max_layer_area`, `bottom_layers`, `transition_layers` and `first_layer_bevel`. A resin that `extends` another takes the limits it does not give. Each part is held to its own resin's, so one assembly may mix resins, and a finding names the line its limit came from: `[materials.blu] max_layer_area`, or `[sla] max_cup_area, aicad's provisional default`.

**Where the defaults come from.** `max_overhang` (71deg from vertical, 19deg from level), `max_ledge` (3mm) and `max_bridge` (21mm) are [Formlabs' figures for the Form 2](https://formlabs.com/global/support/Design-Specs/), printing Clear resin in 0.1mm layers. The 21mm span was a beam 5mm wide, so a wide ceiling may want less. `max_cup_area`, `max_layer_area`, `first_layer_bevel`, `max_hand_hold`, `max_stuck_area`, `pry_gap`, `roof_fill` and `tilt` are provisional: aicad's own choices, not yet held against test prints. Print a small part first, then set yours from what it shows. `uv run aicad help project` lists every key with its default.

## What it checks

| lint | what it finds | what to change |
|---|---|---|
| `sla-supports-inside` | a ceiling in a hole, slot or hollow that needs supports standing inside the part | a pointed or 45deg top, a slot no wider than `max_bridge`, or another way up |
| `sla-suction-cup` | a hollow sealed behind while its mouth is on the film, or closed for good | a slot or a 3.5mm drain hole where the hollow starts |
| `sla-large-layer` | one layer that cures more than `max_layer_area` | a tilt, slots that break the area up, or a slow lift and an `allow` |
| `sla-first-layers` | an edge on the build plate with no bevel, or one lower than the layers that get extra exposure, which swells them | `Chamfer(0.7 * mm, edges_of=...)`, and a tapered lead on each hole there |
| `sla-way-under` | a part flat on the plate, too low to lever off by hand and with no notch for a screwdriver | `resin.PryNotch(...)`, a bevel 6mm high, less of it on the plate, or a taller way up |
| `sla-hard-to-wash` | a place walled in at the sides and too narrow for a brush, where resin stays through the wash | larger lettering, a wider slot or one open at its end, a larger curve, or a shallower mark |
| `sla-build-volume` | a part too large for the printer this way up | turn it or split it |
| `sla-orientation` | (info) a way up with fewer of these warnings | the `print_direction` it names |

`thin-wall`, `min_wall()` and `max_overhang()` read the same limits.

## Which way up

`print_direction` on a part's class is the way its layers stack, away from the build plate, in the part's own axes. `(0, 0, -1)` prints it top face down, and `(0, 0.5, 0.866)` leans it 30deg.

- **Flat on the plate**, a part needs no supports under it, but its layers are large and its first ones swell. A hole through it is sealed by the plate until something opens into it.
- **Tilted**, its layers are small, but it stands on supports, and every level ceiling, slot and pocket now slopes, so a slicer may fill it with them.

A small solid part usually goes tilted. A plate or a box full of holes often goes flat, shaped for it, as here: the edge on the plate is bevelled, notches let a screwdriver under it, and the screw holes have a lead.

```python
"""A 60 x 40mm cover plate, printed flat with no supports."""
from aicad import Box, Chamfer, Extrude, M3, Holes, Part, Sketch, deg, hole, mm
from aicad.kits import resin


class Cover(Part):
    print_direction = (0, 0, 1)

    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 4 * mm)
        self.notches = resin.PryNotch(self.plate.bottom, self.plate.front)
        self.edge = Chamfer(0.7 * mm, edges_of=self.plate.bottom)
        self.screws = Holes(hole.clearance(M3), at=[(x * mm, 0 * mm) for x in (-24, 24)]).through(self.plate.top)
        self.leads = Extrude(Sketch.circle(2.5 * mm).on(self.plate.bottom).at_each([(-24 * mm, 0 * mm), (24 * mm, 0 * mm)]),
                             0.7 * mm, taper=45 * deg, cut=True)
```

## Fits near the plate

The bottom layers get a long exposure, and the transition layers after them fade to the normal one. All of them swell: 5 and 8 layers of 0.05mm are the first 0.65mm of the part. On the first real plate, a groove with a 0.5mm bevel jammed on the rail it had 0.2mm of play on, because three of those layers had no bevel left. So `sla-first-layers` wants the bevel to go past them all, 0.7mm here. Set `bottom_layers` and `transition_layers` to what your slicer uses. Where a part has to slide, let its lead go deeper still, or print it another way up, with the fit off the plate.

## Getting it off the plate

A low, flat print holds hard to the build plate, a small one too. A hand levers a tall part over the edge of its base, but has nothing to push on a low one. On the first real plate, a mount 38mm tall with 281mm² on the plate came off by hand, while a slice 8mm tall with only 101mm² and no notch stuck. A card 3mm tall with 7070mm² on the plate stuck too, and broke two blades. A large flat screwdriver, twisted in its one notch, got it off.

`sla-way-under` reads it from the shape. The hold a hand levers against is the area on the plate, times half its narrow side over the part's height: 33mm² for that mount, 45mm² for the slice. Over `[sla] max_hand_hold` (35mm²), the part needs a notch for each `[sla] max_stuck_area` (7100mm²) on the plate. Both limits stand on that one plate, so change them as your own prints show.

`resin.PryNotch(face_on_the_plate, flat_side)` cuts a notch by each end of that side, near the corners, or one in its middle where it is too short for two. Twist a large flat screwdriver in one, then slide a plastic scraper in where the part lifts. `count=` cuts more, and `shift=` moves them. Its size comes from `[sla] pry_gap`, 12mm wide, 3mm deep and 1mm high, which is what must stay open once printed. The first layers swell its sides, so it is drawn 13.8mm wide and 3.9mm deep.

**A low notch closes.** Its roof fills in as the layers above it are printed. On two real prints, a notch drawn 1mm high took a screwdriver under 2mm of part, and filled in to about 0.05mm under 9mm of it. Why is not proven: light going on through the part, half-set resin that washing doesn't reach, or both. So aicad allows for a quarter of what is above the roof, up to `[sla] roof_fill` (2mm), a rule that rests on those two prints. The notch comes out 1.8mm high in a card 3mm thick, 2.8mm in a part 8mm tall and 3.5mm in one over 11mm. `sla-way-under` holds a notch of your own to the same rule. Where a hollow lies over the notch, make the floor between them thick enough for a screwdriver to lift by, 1.5mm or more.

The shape is half of it. The first layers' long exposure sets the grip: hold it to what the resin's maker gives for a printer like yours, and [shorten it a few seconds at a time](https://doc.mango3d.io/doc/j3d-tech-s-guide-to-resin-printing/printer-calibration/burn-in-layers-bottom-layers-calibration/) until prints come off and still hold. Never use a razor blade: it snaps.

## Shapes a brush can clean

Resin that the wash leaves behind cures onto the part. A test coupon had 5mm letters and 0.8mm ridges, 0.6mm deep or high, facing five ways. After washing and brushing, the resin was left in small walled-in places: in the sunk D, and just as much in the closed middle of the raised D. Raising the lettering doesn't help by itself.

`sla-hard-to-wash` finds such places: narrower than `[sla] brush_gap` (2mm) and walled in at the sides, like a letter's stroke or loop, a slot's closed end, a tight inward curve or a small hole. Rounding a corner helps only where the curve is large enough for the brush. The 2mm is a guess: the coupon's pockets were up to 1.5mm across. Set your own as your prints show.

It passes an open corner, which a brush reaches if you take care over it, and a groove no deeper than it is wide. It reads flat faces, so look yourself at lettering on a round one. The coupon's flat top came out cleanest and its face sloping up at 45deg worst. That is one print and the reason isn't known, but where you can choose, put fine detail on the flat top.

## Files

[Slicing](slicing.md) adds the supports and writes the printer's own file. `uv run aicad export <file> --each` writes each part under `print/`, already turned the way it prints. `--format fab` adds `resin.md`: each part's way up, what stands on supports, its layer count, its largest layer and how it comes off the plate ([The fab pack](fab.md)).

aicad does not read the supports themselves, the exposure, the resin's temperature or its shrinkage, and it can miss a gap narrower than 1/320 of the part's longest side. Slice the file and look through its layers before printing.
