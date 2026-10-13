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
