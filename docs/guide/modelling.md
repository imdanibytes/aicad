# Modelling

Sketches, operations, datums, patterns, catalog sizes, joints between parts, loads, measuring, a body from a STEP file, and a stepped Gridfinity foot as a ruled loft. [Back to the guide](README.md)

A shape is a **sketch** placed on a face or a datum, then an operation on it:

- **Sketches**: `Sketch.rect`, `circle`, `slot`, `polygon`, `d_shape`, and `Sketch.path()` for any outline of lines and arcs (`.line_to`, `.arc_to(p, radius=)`, `.arc_to(p, through=)`, `.arc_to(p, center=)`, `.fillet`, `.close()`, `.mirror("v")`). A segment's `key=` names the face it becomes (`side["round"]`). `Sketch.rect` (and `Box`) has square corners: a rounded rectangle is a path with `.fillet(r)` at each corner and `.close(fillet=r)` at the start (`rounded()` below).
- **Operations**: `Extrude(sketch, depth)` (`cut=True` cuts, `taper=` tapers), `Revolve(sketch)` about the sketch's v, so a half-section drawn on `Datum.axial("+z")` turns about the z axis (the knob), `Loft` between sections, `Split` a body at a datum, `Draft` faces, `Shell` to hollow, `Holes(spec, depth=None, at=[(u, v)]).through(face)` (a hole spec, `hole.clearance(M3)` and the rest below; a bare diameter `Holes(3.4*mm)` cuts exactly that, nothing added), `Fillet` and `Chamfer` on `edges_of=face` or `edges_between=(a, b)`. `Box` and `Cylinder` are `Extrude` shorthands: a `Box` has the aliases `top`, `bottom`, `front`, `back`, `left`, `right`; a `Cylinder` has `top` and `bottom` (its round face is `side`).
- **Datums**: `Datum.offset`, `Datum.offsets` (named levels), `Datum.frame` (a plane anywhere, any way round) and `Datum.axial` (the plane through an axis).
- **Patterns**: `.at_each(poses)` on a sketch, a feature or a part, with `grid(nu, nv, pitch_u, pitch_v)` and `polar(n, radius)`; `pattern[i]` is one instance. A pose is `(u, v)`, `(u, v, n)` (n along the frame's normal), `Pose(u, v, n, turn)` or a point of the part, `xyz(x=, y=)` (after `.on(face)` with no offset), so a part can be placed in 3D: `Peg().at_each([(0*mm, 0*mm, 0*mm), (20*mm, 0*mm, 30*mm)])`.
- **Assemblies**: `.at()`, `.on()` and `joint(anchor, moving, offset=, turn=, flip=)` place children; `gap(a, b, at_least=, at_most=)`, `no_interference`, `fits` check them.
- **Sizes from the catalog and the project**: a hole spec names the hardware and what the hole is for, `hole.clearance(M3)`, `hole.clearance(M3_FLAT, seat="countersink")`, `hole.insert(M3_HEATSET)`, `hole.bore(D_SHAFT_6, fit="press")` ([Holes](holes.md) and `aicad help holes`); a printed bearing seat is `hole.bore(BEARING_608, fit="press")` (22.1mm, never under the ring), while `fit(BEARING_608, "press")` is the old helper for a machined seat or an explicit `[fits]` allowance, its modelled interference declared with `no_interference(allow=)`. The older `clearance(M3)`, `insert_hole(M3_HEATSET)` and `fit(24*mm, "press")` still work, as bare sizes. The catalog has M2.5 to M6 bolts and ISO 10642 flat heads (`M3_FLAT` to `M6_FLAT`), the #6-32 wall plate screw (`UNC6_32`, `aicad catalog 6-32`), the 1/4-20 and 3/8-16 camera screws (`UNC1_4_20`, `UNC3_8_16`), M2.5 to M4 inserts, shafts (`D_SHAFT_6`, `SHAFT_1_4`) and panel parts (`PANEL_M8`, `PANEL_M12`, `JACK_712A`), Keystone's battery contacts for AA, AAA, C and D cells (`KEYSTONE_209` and the rest, `aicad catalog contact`, which the `cells` card sizes a bay from), and #6 to #12 wood screws, countersunk and pan head (`WOOD_8`, `WOOD_8_PAN` and the rest, `aicad catalog wood screw`, whose pilots and countersinks the `wood_screws` card gives); `aicad catalog bolt` shows how to declare one it lacks (`Bolt(..., clearances={...})`, `Insert(...)`).
- **Joints between parts**: in an `Assembly`, `Cut(target, by=tool)` cuts one child by another (or by a `Tool`, a body that only cuts), and `meeting(a, b)` is where two children overlap. Cuts on one target apply in the order recorded, and a tool wholly inside its target (a screw modelled inside a solid part) leaves a closed void: `internal-void` warns. The wood kit names the joints a woodworker cuts, made of exactly these: `self.fl = wood.finger_joint(self.front, self.left, reason="...")`, `wood.rebate`, `wood.dado`, `wood.groove`, `wood.mitre`, `wood.butt`, and `wood.butt_hinge(self.back, self.lid)`, which places the hinges and cuts their mortises (`from aicad.kits import wood`). Size the boards to overlap by the joint's depth (`wood.dado_depth(18*mm)` is 6mm) and the kit cuts it; a joint a woodworker would not cut is `bad-joinery`, with the fix (the `making-joints` skill).
- **Loads and plugs**: `self.port("shelf", self.arm.top, load="down")` says which way the mating part pushes, in the part's own axes. The load lints read it: `port-obstructed` (material stands on the port's face), `load-on-brace` (the load bears on a slope, or pulls the part off the face: a bracket upside down), `load-across-layers` (a printed part loaded across its layers; `[fdm] print_direction` says how it prints) `load-unsupported` (a load on a face nothing bears on: state it where the parts touch) and `load-unstated` (a part jointed by a hardware hole pattern, a board on its standoffs, with no load where it touches its carrier: the pattern takes no `load=`, so state it on the face it rests on). A `Plug(connector=USB_C)` (`aicad.kits.electronics`) jointed to a board's socket port and cut from the case makes the opening the plug needs; `opening-too-small` warns if the plug cannot reach its seat. `aicad help lints` lists every lint (the `mounting-and-bracing` and `fitting-parts` skills).
- **Measuring**: `aicad measure` takes paths and functions: `knob.bore.side[arc].diameter` (a flat face whose outline is one circle has a `diameter` too), `distance(a, b)`, `mass(x)`, and `bbox(x)` of a part, or of a feature, an instance or a pattern for what it contributes (`bbox(knob.ribs[0])`); `.bbox_center` is the middle of a part's or a face set's box (`knob.bbox_center`).

A countersink or a counterbore is the hole spec's seat, cut at the head's own size and angle: `Holes(hole.clearance(M3_FLAT, seat="countersink"))`, never a chamfer guessed at the rim. A `Chamfer` on a hole's rim is a lead-in, `Chamfer(0.5 * mm, edges_between=(self.plate.top, self.holes.wall))`: `holes.wall` is the wall of every hole in that `Holes` feature, so this chamfers them all: use one `Holes` per group of holes to treat alike. A query's `tag=` glob matches paths, not op names: `faces(bracket, tag=*sink*)` finds the chamfer named `sink`, so give features meaningful names. The table of every feature is [The feature reference](features.md), `aicad help features`.

**A stepped, tapered profile with rounded corners** is a ruled `Loft` through sections on `Datum.offsets` levels, one section per level where the profile turns. Every section is the same kind of sketch (here each a `rounded()` path), so the loft's sides keep their keys. Assign the datums to `self` (an inline `Datum` is refused) and index them, `self.levels[i]`. The foot of a Gridfinity bin is one, a 45deg step, a vertical, a 45deg step, with its corners rounded; the numbers below are the standard's (a bin is 41.5mm square on a 42mm grid, 3.75mm corner radius), because a baseplate made to it must take the foot, and its corner radii matter as much as its widths:

```toml project.toml
[project]
process = "fdm"
material = "pla"

[fdm]
min_wall = "1.2mm"
```

```python
"""A Gridfinity-style foot: a ruled loft through four rounded rectangles on four
levels, bottom up, then a slab with the same rounded outline above it."""
from aicad import Datum, Extrude, Length, Loft, Part, Sketch, check, min_wall, mm


def rounded(width, depth, r):
    """A width x depth rectangle about the origin, its corners rounded to r."""
    u, v = width / 2, depth / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


# the profile, bottom up: each level's height and its inset from the outline (Gridfinity)
PROFILE = [(0 * mm, 2.95 * mm), (0.8 * mm, 2.15 * mm), (2.6 * mm, 2.15 * mm), (4.75 * mm, 0 * mm)]


class Foot(Part):
    size: Length = 41.5 * mm  # the 42mm grid less 0.5mm
    radius: Length = 3.75 * mm  # the outline's corner radius; each section's is this less its inset
    slab: Length = 2 * mm

    def build(self):
        self.levels = Datum.offsets(self.origin, [h for h, _ in PROFILE])
        self.foot = Loft([rounded(self.size - 2 * inset, self.size - 2 * inset, self.radius - inset)
                          .on(self.levels[i]) for i, (_, inset) in enumerate(PROFILE)], ruled=True)
        self.body = Extrude(rounded(self.size, self.size, self.radius).on(self.foot.end), self.slab)

    def checks(self):
        yield min_wall()
        yield check("the bottom section's corners stay round", self.radius - PROFILE[0][1] > 0 * mm)


__main_part__ = Foot
```

For a bin of several cells, build the body that joins the feet first (a loft that touches nothing yet is refused, `invalid-solid`), then one loft per cell, its sections `.on(self.levels[i], offset=(x, y))`, each assigned to `self` in a loop (`setattr(self, f"foot_{k}", Loft(...))`); a `Loft` takes no `.at_each()`, though a part holding one does. `aicad measure parts/foot.py "foot.foot.start"` gives the bottom's area, 1266.81mm², a 35.6mm square with 0.8mm corners. [iso](../images/m2c/foot-iso.png) The `gridfinity` spec card has these sections with their sources (`gridfinity.bin(2, 1, 3).foot_profile()`, and `lip_profile()` and a baseplate's `socket_profile()`), and a bin that follows it has its outline, feet and height checked (`aicad card gridfinity`).

## A body from a STEP file

`StepFile("vendor/bracket.step")` is the solid in a STEP file, as a feature: a maker's model, or a part drawn in another CAD system. The path is from the project's root, and the part rebuilds when the file changes. Assign it first, then cut, drill, round and port it like any body:

```python fragment
from aicad import Chamfer, Holes, M4, Part, StepFile, hole, mm


class Bracket(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = StepFile("vendor/bracket.step", faces={"pad": (0*mm, 0*mm, 12*mm)})
        self.mounts = Holes(hole.clearance(M4), at=[(0*mm, 15*mm)]).through(self.body.faces["pad"])
        self.edge = Chamfer(1*mm, edges_of=self.body.top)
        self.port("seat", self.body.bottom)
```

- **Faces.** `top`, `bottom`, `front`, `back`, `left` and `right` are the flat faces at the body's outermost extent, in the part's own axes. Any other face is named by a point: run `aicad query parts/bracket.py "faces(bracket)"`, which prints every face with its centre, and give that centre in `faces=`.
- **Axes and units.** Lengths are converted to mm from the file's unit. The body keeps the file's axes; `.at(x, y, z, turn=, axis=)` or `.on(ref)` moves it.
- **Several solids.** A part is one solid, so a file holding more is refused with a list of them. Take one with `solid=0`, join touching ones with `solid=[0, 1]` (a motor's case and its shaft), or write one part for each: they share the file's axes, so they line up unplaced.
- **A bought part.** Give the class `process = "none"` and its given mass, `weighs = 340*g`; a thing the design is only built around also takes `reference = True`.

A STEP file holds shape only. Checks that measure the body (walls, overhangs, pockets, overlaps, mass) read it as any other. Checks that read features see only what the part adds: an imported hole has no depth or thread to `screw_fits` and the hole lints, the fab pack lists it in `GAPS.md` as in no `Holes` feature, and an imported edge has no dimension on the drawing. The info `step-file` says this on each build.
