# Parts made in several steps

A casting whose deck is milled, a shaft turned and then ground: how a part says the steps it goes through, what each step's checks read, and what the fab pack gives the foundry and the shop. The full reference is `uv run aicad help Part.machined`. [Back to the guide](README.md)

A part's `process` is its first step. It makes the blank. Each later step is said inside `build()` by the faces it takes to size, with `self.machined(...)`. The model is always the finished part: aicad works the blank back from it.

```python
from aicad import Box, Draft, Holes, M6, Part, deg, hole, mm, xyz


class Foot(Part):
    """A cast iron foot: its base and its bore are machined, its two bolt holes drilled."""

    process = "cast"
    material = "grey_iron"

    def build(self):
        self.body = Box(80 * mm, 50 * mm, 30 * mm)
        self.sides = Draft([self.body.left, self.body.right, self.body.front, self.body.back], angle=2 * deg,
                           neutral=self.body.bottom)
        self.bore = Holes(24 * mm).through(self.body.top)
        self.cored(self.bore)
        self.machined(self.body.bottom, self.bore, allowance=2 * mm)
        self.taps = Holes(hole.tapped(M6), depth=12 * mm, at=[xyz(x=-28 * mm, y=0 * mm), xyz(x=28 * mm, y=0 * mm)]
                          ).through(self.body.top)
```

## Saying a step

- **`by`** is the process that does it: `"cnc"`, `"turn"` or `"wire"`. Without it, the step is done on the shop's own machine.
- **`step`** names it, so one process may come twice: `step="ground"` after a first cut. Steps are done in the order `build()` first names them.
- **`allowance`** is what the step takes off, and `varies` how far that figure may be out on the blank. A casting's is `[cast] allowance` and a forging's `[forge] allowance` where none is given. A face in several steps stands proud by the sum of what is still to come off.
- **Holes in a casting or a forging** are drilled in the shop's step without being named. One that `self.cored(...)` names is formed by a core. One that is both cored and machined is cast under size, then bored.

```python fragment
self.machined(self.journal.side, by="turn", allowance=2 * mm, varies=0.5 * mm)
self.machined(self.journal.side, by="cnc", step="ground", allowance=0.3 * mm)
```

## A weldment that is machined

An assembly says it the same way, of its parts' faces. Its first step is the joining, and these come after it: the foot alone is still cut to its finished size, and the steps are the assembly's.

```python fragment
self.machined(self.foot.plate.bottom, allowance=3 * mm, varies=2 * mm)
self.machined(self.left.bore, self.right.bore)
```

Whether the shop can really cut what is left, in these setups, with these tools and clamps, is `making.route_ok`'s to prove: it reads the same steps (`uv run aicad help making`), and `toolpath.gcode_ok` has FreeCAD write the G-code for that route and checks it (`uv run aicad help toolpath`), for a casting, a forging, a bent part or a weldment. [examples/bearing_stand](../../examples/bearing_stand/) is one.

## The processes that make a blank

- **`"cast"`**, sand casting: draft, undercuts, walls and inside corners against the mould's two halves, and `cast-look`, which says where a casting reads as a set of boxes. The `designing-castings` skill leads a design through it.
- **`"forge"`**, closed-die forging: draft, undercuts, webs, ribs, inside and outside corners against the two dies (`[forge]`). A die has no core, so a hole is drilled and a pocket across the pull is machined.
- **`"mould"`**, rubber or plastic moulding.

Give the line where the mould or the dies part with `mould = Mould.two_plate(pull, parting=...)` on the class (`from aicad.kits.formed import Mould`); without it, the up-facing faces go to one half and the down-facing ones to the other.

`"wire"`, wire EDM, makes a whole part from plate or cuts the named faces of another: a straight wire must pass right through the part at each one, and it leaves its own radius in every inside corner (`[wire]`).

## What reads them

- **Checks.** Each step's process checks the faces that step makes, and no others: a casting's draft is read on the faces the mould forms, and a cutter's reach on the ones machined after.
- **The fab pack.** A casting or a forging gets its body as it leaves the foundry or the forge, with the metal the later steps take off still on it, beside the finished part. Its page (`castings.md`, `forgings.md`) lists the steps with their allowances. A hole it could not close, or a face it could not grow, is named there.
- **The hole table.** A cored hole is a row of kind `cored`, with the size it is cast at when it is bored after: `Ø24, cast Ø20`.

[The fab pack](fab.md) says where the files are.
