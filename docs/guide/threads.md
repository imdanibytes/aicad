# Threads

Modelled screw threads: `thread.metric`, `Thread`, `hole.tapped` and `threads_mate`; the full reference is `uv run aicad help threads`. [Back to the README](../../README.md#documentation)

A screw thread is modelled, never drawn by hand (`aicad help threads`, `from aicad import thread, Thread, threads_mate`). `thread.metric("M10")` is the ISO 68-1 thread at ISO 262's coarse pitch (`thread.trapezoidal("Tr10x2")` a lead screw's), `Thread(M10, length).on(face)` a screw's thread on a face, `Holes(hole.tapped(thread.metric("M10")))` a nut's, and `threads_mate(screw.thread, nut.tapped)` proves they mate: coaxial, engaged at least 0.8·d, and clear over at least 20deg of a turn, the screw turned rigidly to 36 phases. On an FDM part each thread moves `[fits] thread` (0.2mm a side) away from its mate: M6 and up print reliably (M6 at its limit at 0.2mm: M8 and up have room to raise it), M5 warns and below M5 is refused (use `hole.insert` or a pilot). On a machined part `hole.tapped` stays cosmetic (the tap drill, the thread named) unless `modelled=True`.

```toml project.toml
[project]
process = "fdm"
material = "petg"
```

```python
"""A thumb screw in a printed nut."""
from aicad import Assembly, Cylinder, Extrude, Holes, Part, Sketch, Thread, hole, mm, thread, threads_mate

M10 = thread.metric("M10")
NUT = thread.nut_hex(M10)  # ISO 4032: 16mm across flats, 8.4mm thick


class ThumbScrew(Part):
    def build(self):
        self.knob = Cylinder(15*mm, 8*mm)
        self.thread = Thread(M10, 15*mm).on(self.knob.top)
        self.allow("potential-overhang", on=self.thread, reason="a 60deg thread's flank, as on any printed screw")


class Nut(Part):
    def build(self):
        self.body = Extrude(Sketch.polygon(6, across_flats=NUT.across_flats), NUT.thickness)
        self.tapped = Holes(hole.tapped(thread.metric("M10"))).through(self.body.end)  # one thread: M10's
        self.allow("potential-overhang", on=self.tapped, reason="an internal thread's flank, as in any printed nut")


class Clamp(Assembly):
    def build(self):
        self.screw = ThumbScrew().at(0*mm, 0*mm, -2*mm)
        self.nut = Nut().at(0*mm, 0*mm, 8*mm)

    def checks(self):
        yield threads_mate(self.screw.thread, self.nut.tapped)


__main_part__ = Clamp
```

## Wrench flats

A turned part a spanner holds (a valve body, a bonnet, a union nut, a fitting) gets its flats with `WrenchFlats`:
two opposite flats, or six (a hex), milled across the round by their width across flats, along a length, on the
placement's axis (`.on(face)` or `.at(x, y, z)`; unplaced, the part's origin along +z), the first flat facing the
frame's +u turned `angle`.

```python
from aicad import Cylinder, Part, WrenchFlats, deg, mm, spanner_fits

class Fitting(Part):
    process = "turn"
    material = "brass"

    def build(self):
        self.round = Cylinder(20*mm, 40*mm)
        self.hex = WrenchFlats(36*mm, 16*mm, flats=6)                                  # a hex 36 from z 0 to 16
        self.flats = WrenchFlats(27*mm, 12*mm, angle=90*deg).at(0*mm, 0*mm, 26*mm)  # two flats 27 across, facing ±y

    def checks(self):
        yield spanner_fits(self.hex)  # the flats at least as long as a 36mm spanner's jaw is thick
```

- **Sizes.** The width across flats is one of ISO 272's (the hexagon products' series: 10, 13, 16, 18, 21, 24, 27,
  30, 36, 41, ...) or a size ISO 3318 makes an open-end spanner for (17, 19, 22, 32 among them); anything else is
  refused naming the two nearest. Flats as wide as the diameter they are cut across, or leaving a flat narrower than
  a quarter of their width across (a spanner bears only on its corners), are refused with the sizes that fit.
- **Faces:** `flat` (every flat) and `shoulder` (where they stop in material); a hex's corners stay round where the
  round is smaller than its width across corners.
- **Turning.** Flats are milled in a second setup: on a `turn` part the `turn-off-axis` lint reports them allowed by
  themselves ("the wrench flats are milled, a second setup"), no `allow` needed.
- **Drawing.** `aicad drawing` calls them out, `AF 36 hex` or `AF 41 (2 flats)`, with their length along the axis.
- **The spanner.** `spanner(36*mm)` is the open-end spanner of that size: ISO 3318's head widths, its head's thickness
  and length typical (no standard gives them). `spanner_fits(flats)` checks the flats take its jaw. It is not a
  `reach` tool: `reach` sweeps a tool along a screw's axis, a spanner comes at the flats square to it.

The valve example (`examples/valve`) has a hex 36 on its body and two flats 41 on its bonnet.
