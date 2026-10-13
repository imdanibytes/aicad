# Layout

`Stack` levels, `xyz()` points, what measures and checks take, and a part's print direction; the full reference is `uv run aicad help layout`. [Back to the README](../../README.md#documentation)

State a relation once and read it everywhere (`aicad help layout`). A `Stack` names the levels along an axis and sums them once: `LEVELS = Stack(floor=2 * mm, standoff=5 * mm, board=1.6 * mm, headroom=8 * mm)` gives `LEVELS.top("board")` (8.6mm), `LEVELS.height` (16.6mm) and `LEVELS.explain()`, and `yield LEVELS.check("board", self.board)` fails when the board leaves its level, naming both ends and the fix (`within=True` passes a part that lies inside its level, such as a button beside a taller OLED). `xyz(x=, y=, z=)` places a feature or a hole at a point of the part wherever a face offset is taken, each pose of `.at_each()` included. Measures and checks take what you name: a feature measures as its faces, a split face as its pieces, a D-bore's diameter as its arc; `gap()` takes a datum port as its plane; failures name where (an overlap's box, a gap's nearest faces, a chamfer's failing edges and the size that works). A part's class can set its own `print_direction`.

```toml project.toml
[project]
process = "fdm"
material = "petg"

[fdm]
min_wall = "1.2mm"
```

```python
"""A tray whose heights come from one Stack, its USB opening placed in its own axes."""
from aicad import USB_C, Box, Extrude, Part, Sketch, Stack, mm, xyz

LEVELS = Stack(floor=2 * mm, standoff=5 * mm, board=1.6 * mm, headroom=8 * mm)


class Tray(Part):
    def build(self):
        self.body = Box(50 * mm, 40 * mm, LEVELS.height)
        self.pocket = Extrude(Sketch.rect(46 * mm, 36 * mm).on(self.body.top),
                              LEVELS.height - LEVELS.thickness("floor"), cut=True)
        self.usb = Extrude(Sketch.circle(1.5 * mm).on(
            self.body.left, offset=xyz(y=0 * mm, z=LEVELS.top("board") + USB_C.socket_h / 2)), 3 * mm, cut=True)


__main_part__ = Tray
```
