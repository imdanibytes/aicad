# An assembly

An `Assembly`: placing children (`.at()`, `.on()`, `joint()`), the checks between them, ports, sub-assemblies and face frames. [Back to the guide](README.md)

A part has a body; an `Assembly` has child parts and no body of its own. Each child is placed with `.at(x, y, z, turn=)`, `.on(ref)`, or `joint(anchor, moving)`, which brings a child's port onto a port or datum, facing it. The assembly's `checks()` hold the checks between its children: `gap(a, b, at_least=, at_most=)` between two faces (`at_most` holds over their width where they face each other; `nearest=True` holds it to their nearest points, for a round side by a flat one; `at=self.slide.to(40 * mm)` reads it at a position of a motion, not as built), `no_interference(a, b)` (or `no_interference(a, b, c, ...)`, each pair: the `parts-overlap` lint already warns of any pair in the tree), `fits(a, inside=b)` (`b` closed round `a` along two of its axes; `open=("+y",)` names a side open by design). `.at()` also takes one `Pose(u, v, n, turn)`, on a child, a sketch or a feature alike: `Peg().at(Pose(20*mm, 5*mm, turn=90*deg))`; `turn=` turns a child about +z (`.at(x, y, z, turn=)`), which is how a gear is phased.

```toml project.toml
[project]
process = "fdm"
material = "petg"
```

```python
"""A pen pot standing in a desk tray: two printed parts, the tray placed with
.at() and the pot jointed to the tray's floor, so it moves with the tray."""
from aicad import Assembly, Extrude, Length, Part, Sketch, deg, gap, joint, min_wall, mm, no_interference


class Tray(Part):
    width: Length = 120 * mm
    depth: Length = 80 * mm
    floor: Length = 3 * mm
    rim: Length = 6 * mm  # the walls' height above the floor
    wall: Length = 2 * mm

    def build(self):
        self.body = Extrude(Sketch.rect(self.width, self.depth), self.floor + self.rim)
        inside = Sketch.rect(self.width - 2 * self.wall, self.depth - 2 * self.wall)
        self.pocket = Extrude(inside.on(self.body.end), self.rim, cut=True)
        self.port("seat", self.pocket.end)  # the floor's top: n +z, u +x, v +y, at its centre
        self.port("end_wall", self.pocket.side["-u"])  # the inside of the -x wall

    def checks(self):
        yield min_wall()


class Pot(Part):
    radius: Length = 20 * mm
    height: Length = 90 * mm
    wall: Length = 2 * mm

    def build(self):
        self.body = Extrude(Sketch.circle(self.radius), self.height)
        inside = Sketch.circle(self.radius - self.wall)
        self.hollow = Extrude(inside.on(self.body.end), self.height - self.wall, cut=True)
        self.port("foot", self.body.start)
        self.port("side", self.body.side)


class DeskSet(Assembly):
    def build(self):
        self.tray = Tray().at(0 * mm, 0 * mm, turn=90 * deg)  # its long side runs front to back
        self.pot = Pot()
        joint(self.tray.seat, self.pot.foot, offset=(-30 * mm, 0 * mm, 0 * mm))  # along the tray's own u

    def checks(self):
        yield gap(self.pot.side, self.tray.end_wall, at_least=5 * mm, at_most=10 * mm, nearest=True)
        yield no_interference(self.pot, self.tray)


__main_part__ = DeskSet
```

The `toml project.toml` block is the project the file lives in ([A project](projects.md)). The joint's offset is in the tray's own frame, so turning the tray takes the pot with it. Ports are how an assembly names a child's faces: `self.tray.seat`, not `self.tray.pocket.end`. Ports and params share one namespace: `self.port("floor", ...)` in `Tray` is refused (`duplicate-name`), since `floor` is a param. So in the assembly `self.tray.floor` is always the param, 3mm, and `joint(self.tray.floor, ...)` or `.on(self.tray.floor)` says so: `tray.floor is a parameter of tray (3mm), not a face or port`. Several copies of a part are one pattern, `Pot().at_each([...])` (the bookshelf's posts).

**Step by step.** `attach(moving, to=anchor, at=xyz(...), gap=, turn=, flush=)` is a joint that reads as a step: it puts `moving` against `anchor`, and `at=` is a point in the anchor's part's own axes, so a leg goes under a corner of the top wherever the top stands. Either end can be a port or a child's outer face by its normal, `self.top.facing("-z")`: the outermost flat face of that child facing that way, as cut by the assembly; where two are equally outermost, `facing("+z", at=xyz(...))` takes the one under the point. Two hole patterns put the holes on the holes and take no `at=`. A list of new children names each, `self.legs = [Leg() for _ in range(4)]` is `legs[0]` to `legs[3]`, each with its own params (an override `table.legs.length` sets them all, `table.legs[2].length` one); a list of kit calls names each call's nodes `tenons[0]_meeting`. A part held by an `attach()` alone goes on with what it is attached to in the build order, so a peg driven after its breadboard is attached to the tongue it pins, not the breadboard. [examples/monitor_stand.py](../../examples/monitor_stand.py) and [the table](../../examples/table/parts/table.py) are written this way.

**Holes drilled under a part.** `drill(target, name, spec, under=..., side="near", depth=None)` is the step after a part is placed on another: "drill the base under the tray's screws". It records a `Holes` of `spec` (`hole.tapped(M4)`, `*tap(M5, 10*mm)`, `hole.clearance(M5, seat="counterbore")`; a plain diameter is refused) on `target` as `target.<name>`, one hole on each of the mate's hole axes, so the holes follow the part wherever it is placed and the placement is written once. `under=` is the mate's holes: a child's `Holes` (`self.tray.screws`), a hole-pattern port, a frame port (one hole on its axis) or a list of them. The holes start on the target's flat face the mate stands on; `side="far"` drills from the opposite face along the same axes, for a counterbore from under. The drill runs after the placements of the target and the mate and after every cut on the target, so a hole never moves what stands on it. The holes are `target.<name>` everywhere, as if the part's own `build()` had made them: `screw_fits(into=self.base.tray_taps)`, the hole checks, the drawing's callouts and the fab pack's hole tables read them, and `aicad inspect router.base.tray_taps` says what they were drilled under. The part built alone has none of them, and its build says so in one info line (`drilled-in-assembly`). A pattern of parts or one of its instances is refused as a target (`bad-drill`: they share one body). [The router](../../examples/router/parts/router.py) drills its base this way under the feet, the Y stage, the brackets, the tray, the drivers, the supplies and the bay's posts.

**Sub-assemblies.** A machine is made of repeated sub-assemblies: two belt axes, four corner brackets. Build one as an `Assembly` in its own frame and place it twice, the second `.at(..., turn=90*deg)`. A parent's checks name only what a child exports: `self.port("carriage", self.carriage)` exports a part, `self.port("travel", self.slide)` a motion of the child's own parts (a `mech.Slide`, `Swing`, `Follower` or `Train`), and a level up `self.port("pen", self.head.pen)` re-exports a child's export, one level at a time (`self.gantry.head.pen` is refused). The machine names them through the child, `self.x.carriage` and `self.x.travel`, in any check: `no_interference`, `gap`, `screw_fits`, `reach(..., at=self.x.travel.to(40*mm))`, `belt_ok`, `drives`, `holds`, and `mech.turns_ok(self, [self.x.travel, self.y.travel])`, each motion moved in its own sub-assembly's axes. A check that reaches a part the child does not export is refused, naming the port to add (`plotter.x.carriage is inside x, which does not export it: add self.port("carriage", self.carriage) in BeltAxis.build()`), and messages name parts by their path (`x.carriage at 40mm`). [examples/plotter/](../../examples/plotter/) is a whole machine built this way; `aicad help addressing` has the rules.

**Riders.** `self.ride(rider, on=host)` in `build()` says a part rides on another wherever it moves: an O-ring in its piston's groove, a bolt in its link, a shim on its bearing. Both are parts of the assembly (a direct child, or one exported up). The rider moves with its host in `fluid.passages_ok`' and `walls`' `moved=`, in a `mech` motion's strokes and poses (a `Slide`, a `Swing`, a `Linkage`'s link, `render --animate`, `reach(at=)`) and in `build_order`, where it goes on in its host's step (`aicad.core.part.riders_on` reads them, transitively). A rider on itself or a ride round in a circle is refused (`bad-feature-args`).

**Kit joints across sub-assemblies.** `framing.nail`, `notch`, `trim` and `tie` take a member a sub-assembly exports (`self.port("sole", self.sole)` in the wall, then `framing.nail(self.front.sole, self.floor.joist_j, ...)` in the shed): the joint is recorded by its path below the calling assembly, a cut placed by composing the sub-assembly's `.at()` with the member's (`kits.frame_in`). The member a notch or trim cuts stays a direct child of the calling assembly (a cut is its assembly's); a sub-assembly placed on a face or a datum is refused, since the kit reads its placement. Wood joints stay between direct children. `examples/shed` is a floor and four wall panels, each framed flat in its own assembly and nailed to the floor and to each other.

**A large machine.** Repeat parts with patterns (`.at_each`, `grid`, a pattern of a sub-assembly): an instance shares its prototype's body, so it is built, meshed and written once. A tree over the 9 KB reply budget pages by itself: alike instances print as one range (`machine_scale.base_screws[0-39] (CapScrew x40)`), then the tree is depth-limited, and its last line names the calls that reach the rest (`aicad inspect FILE PATH`, `--depth N`, `--kinds part,feature,port,param`; [The CLI](cli.md)). `aicad export --format step` of an assembly writes a structured STEP: a product per part class, an instance per placement, and one product for alike sub-assemblies (eight carriages are one product placed eight times). `tests/fixtures/machine_scale` is a 300-part frame built this way.

**How a large reply is cut.** Each step below is taken only when the text before it is over its budget, so a small model's replies are as they always were, and the JSON (`--json`, MCP's structured reply) is never cut.

- *The tree* (`build`'s and `inspect`'s, 9,000 bytes, `TREE_BUDGET`): first in full; then with alike pattern instances collapsed to one range; then depth-limited, from the deepest depth down to the node alone. At each depth `inspect` first lists every kind, then sheds them from the parts below the inspected node in this order: the params block goes first (each part's kind, placement, process and material lines: `--kinds part,feature,port`), then the features (`--kinds part,port`), then the ports, leaving a line per part (`--kinds part`); the inspected node's own lines are always whole. `build`'s short tree has a line per part already, so it sheds nothing and only goes shallower. A cut tree ends with a summary (`parts 300 (12 classes, 250 in patterns)  features 602  ports 0`, `inspect` only), each class's count (`classes: CapScrew x152, Washer x40, ...`, most first) and a line naming how it was cut and the calls that page (`tree: 300 parts, patterns collapsed, kinds part,port (9 KB budget): ...`). An explicit `--depth` or `--kinds` is obeyed, its patterns collapsed only when it is over budget.
- *Diagnostics* (4,000 bytes of rows, `DIAG_BUDGET`, the check rows not counted): rows that differ only by a pattern index (the same level, code, source line, allowance and count, and the same message once the index is taken out) print once, with the range and how many: `machine_scale.brackets[0-15]  info  cnc-stock  (16 alike)  machine_scale.brackets[i]: 40 x 40 x 40mm, ...`. Identical rows share one row with `(×N)` whatever the size.
- *A failing `no_interference`* (a message over 8,000 bytes, `CLASH_BUDGET`): the first three overlapping pairs print in full, and the rest are counted, grouped where alike (the same pattern offsets and the same volume): `...; and 37 more pairs alike (base_screws[i] and base_washers[i], 56.478mm³ each; 2259.12mm³ in all)`.

**Face frames.** `.on(face, offset=(u, v))`, `Holes(at=[(u, v)])` and a joint's offset measure from the face's centre along its frame. n is the outward normal; v is the part's +z projected onto the face (its +y when the face is horizontal), and u = v × n, to your right as you face the face. So on a box's `top`, u is +x and v is +y; on its `bottom`, u is −x; on its `front`, u is +x and v is +z. Role names follow the feature's placed orientation, not the world: a box placed `.on(x.bottom)` hangs down, so its `top` points down (−z). `aicad help frames` has the rules, and `aicad help features` the default-pose frames of the common roles. `aicad inspect` shows both: a face gives its frame (`frame  origin (0, 120, 18)mm  n +z  u +x  v +y`) and a feature lists which way each of its faces points (`face shelf.foot1.top  n -z`).
