"""A two-step stool in pine for children to reach a bathroom sink: two sloping
sides, two steps and a back rail, all housed in dados, glued and screwed.

Intake:
- purpose: let children reach the bathroom sink (given);
- what it carries: a child standing on a step, up to about 40kg with the
  shock of stepping up; checked below for a 100kg adult as a safety margin
  (assumed);
- height: the top step's top about 450mm above the floor (given); so two
  steps of 225mm each, the lower step at 225mm (assumed: equal rises);
- must not tip or wobble when a child stands on the edge of a step (given):
  the sides slope outward, so the feet stand well outside every step's edge,
  and the sides are cut away between two feet each so the stool sits on four
  flat feet (assumed: the conventional way to stop rocking on a floor that is
  not quite flat);
- light enough for the children to move (given): about 3 to 4kg at most
  (assumed), with a hand slot in the top step to carry it by (assumed);
- material: pine, planed stock 15mm for the sides and the rail, 18mm for the
  steps (given: pine; the thicknesses assumed, common planed sizes);
- process: furniture, woodworking, a table saw or router for the dados and
  the hand slot, a jigsaw or bandsaw for the side's outline (assumed);
- plain or fancy: plain (assumed), edges to be eased with sandpaper by hand
  (not modelled; no sharp corners for children), a clear water-based finish
  for a bathroom (assumed, not modelled);
- fixings: glue in every dado plus 4mm wood screws through the sides into the
  step ends (assumed; the convention for a loaded housing is glue and
  fixings). The screws go in from outside, countersunk, their heads to be
  plugged or filled.

Options considered:
1. Sloping sides, each step and a back rail housed in a dado, glued and
   screwed (chosen). Long grain carries the load, the dados take it into
   the sides, and the sides' feet are the widest part, so it cannot tip.
2. The same sides with each step resting on a pair of cleats screwed to the
   sides, the rail butted between them (modelled in
   `parts/step_stool_cleats.py`). `aicad compare parts/step_stool.py
   parts/step_stool_cleats.py` gave: 5 parts and 3478g against 9 parts
   (four more cleats) and 3699g, with no hand slot yet in the second, and
   the differences are the 4 cleats, and the dados against butts and
   cleats; 17 checks pass in the first, 14 in the second. Chosen 1: fewer
   pieces and fixings, lighter (a user asked for light), the dados resist
   racking where cleats are only glued and screwed, and the steps do not sit
   on four small screws.
3. Four legs with aprons and two step tops (a table-like frame): more
   pieces, joints and weight; not modelled, ruled out on those grounds.

The top step's top is the modelled 450mm; the sides run `lip` (12mm) past it,
so the top step sits in a dado, not an end rebate (a loaded board in an end
rebate pulls out of it, `making-joints`); that lip is a guard against a foot
sliding off the end of the step. The lower step and the back rail are housed
across the sloping faces; the steps' ends are flush with the slope at their
top corner.

Bill of materials:
- 2 x pine side, 15mm, 410 x 462mm, cut as a trapezoid with a relief
  between two feet (the cut list is the model's bounding boxes);
- 1 x pine lower step 320 x 305mm, 18mm; 1 x pine top step 320 x 200mm, 18mm
  with a 120 x 30mm hand slot;
- 1 x pine back rail 320 x 70mm, 15mm;
- 12 x 4 x 35mm countersunk wood screws (3 + 2 + 1 per side), PVA glue
  (water-resistant, D3, for a bathroom);
- finish and sanding: not modelled.

Not modelled: grain direction (the sides' grain runs vertically, the steps'
and the rail's along x, so a step's depth is across its grain, like the
sides', and they swell together), glue, wood movement, the screw plugs.

    aicad build parts/step_stool.py --root <this project>"""
from aicad import Assembly, Bolt, Box, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch
from aicad import check, clearance, deg, mm, no_interference
from aicad.kits import wood

# a 4 x 35mm wood screw: the catalog has metric machine screws only, so its
# own Bolt gives the shank's clearance hole (clearance(), the project's [fits]
# clearance is 0mm for wood); the pilot in the step's end is its core size
SCREW = Bolt(name="4x35 wood screw", d=4 * mm, head_d=8 * mm, head_h=2.4 * mm, nut_af=7 * mm, nut_h=3 * mm,
             clearances={"close": 4.2 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm})
PILOT = SCREW.d - 1.5 * mm  # 2.5mm: the thread's core, a pilot in softwood (typical)
PILOT_DEPTH = 22 * mm  # the screw's 35mm less the side's 10mm under the dado, less a little


class Side(Part):
    """One side, standing: the profile in y (depth, front -y) and z (up); 15mm thick along +x from x = 0."""

    process = "none"  # furniture: no printing or machining lints
    material = "pine"
    base_half: Length = 205 * mm  # half the depth at the floor
    top_half: Length = 100 * mm  # half the depth at the top step's top, `rise` up
    rise: Length = 450 * mm
    lip: Length = 12 * mm  # the side runs this far past the top step
    board: Length = 15 * mm
    foot: Length = 60 * mm  # each foot's width
    relief: Length = 120 * mm  # height of the cut-away between the feet
    z_low: Length = 216 * mm  # the lower step's middle, where its screws go
    z_top: Length = 441 * mm
    z_rail: Length = 375 * mm
    y_rail: Length = 98 * mm  # the rail's middle, from the centre line

    def build(self):
        b, f, r = self.base_half, self.foot, self.relief
        h = self.rise + self.lip
        slope = (b - self.top_half) / self.rise  # the sloping edge's run per unit of height
        t = b - slope * h
        self.plane = Datum.frame(normal="+x")  # u +y, v +z
        outline = (Sketch.path(start=(-b, 0 * mm))
                   .line_to((-b + f, 0 * mm), key="foot_front")
                   .line_to((-b + f + slope * r, r))  # the leg's inner edge parallel to its outer edge
                   .line_to((b - f - slope * r, r))
                   .line_to((b - f, 0 * mm))
                   .line_to((b, 0 * mm), key="foot_back")
                   .line_to((t, h)).line_to((-t, h)).close())
        self.panel = Extrude(outline.on(self.plane), self.board)
        self.port("foot_front", self.panel.side["foot_front"], load="up")
        self.port("foot_back", self.panel.side["foot_back"], load="up")
        # the screws' clearance holes, in from the outside face (x = 0), one datum at each row's height
        # (n -x out of the face, u -y, v +z: a cut runs against n), each countersunk on the outside face
        for name, z, ys in (("low", self.z_low, (-90, 0, 90)), ("top", self.z_top, (-60, 60)),
                            ("rail", self.z_rail, (None,))):
            frame = self.add(f"frame_{name}", Datum.frame(at=(0 * mm, 0 * mm, z), normal="-x"))
            at = [(-(self.y_rail if y is None else y * mm), 0 * mm) for y in ys]
            holes = self.add(f"screws_{name}", Extrude(Sketch.circle(clearance(SCREW) / 2).on(frame).at_each(at),
                                                       self.board, cut=True))
            self.add(f"sink_{name}", Chamfer(2 * mm, edges_between=(self.panel.start, holes.side)))


class Step(Part):
    process = "none"  # furniture: no printing or machining lints
    material = "pine"
    width: Length = 340 * mm  # between the dados' floors, the boards' ends housed in the sides
    depth: Length = 280 * mm
    thickness: Length = 18 * mm

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        ys = (-90, 0, 90) if self.depth > 250 * mm else (-60, 60)
        at = [(y * mm, 0 * mm) for y in ys]  # an end's u is +y on the right, -y on the left: symmetric
        self.pilots_r = Holes(PILOT, depth=PILOT_DEPTH, at=at).through(self.board.right)
        self.pilots_l = Holes(PILOT, depth=PILOT_DEPTH, at=at).through(self.board.left)
        self.port("stand", self.board.top, load="down")


class TopStep(Step):
    """The top step: the same board with a hand slot, along x, in the middle, to carry the stool by."""

    def build(self):
        super().build()
        self.hand = Extrude(Sketch.slot(120 * mm, 30 * mm).on(self.board.top), cut=True)


class Rail(Part):
    process = "none"  # furniture: no printing or machining lints
    material = "pine"
    width: Length = 340 * mm
    height: Length = 70 * mm
    thickness: Length = 15 * mm

    def build(self):
        self.board = Box(self.width, self.thickness, self.height)  # grain along x
        self.pilots_r = Holes(PILOT, depth=PILOT_DEPTH, at=[(0 * mm, 0 * mm)]).through(self.board.right)
        self.pilots_l = Holes(PILOT, depth=PILOT_DEPTH, at=[(0 * mm, 0 * mm)]).through(self.board.left)


class Stool(Assembly):
    width: Length = 340 * mm  # outside, across the sides
    base_half: Length = 205 * mm  # half the depth of the feet's spread (410mm)
    top_half: Length = 100 * mm  # half the depth of the top step (200mm)
    height: Length = 450 * mm  # the top step's top above the floor (given)
    lower: Length = 225 * mm  # the lower step's top
    side_t: Length = 15 * mm
    step_t: Length = 18 * mm
    rail_h: Length = 70 * mm
    rail_gap: Length = 12 * mm  # the rail's top below the top step's underside

    KID_FOOT = 100 * mm  # a child's shoe across (assumed), stood at the step's end
    MARGIN = 50 * mm  # how far inside the feet a load stays (assumed, typical for stools)
    LOAD = 100.0  # kg, an adult as the safety case (assumed)
    PINE_E = 9000.0  # N/mm2, pine's bending modulus (typical)
    SAG = 300.0  # a step may sag its span over this (typical for a stiff board)

    def reach(self, z):
        """Half the side's depth at height z: the sloping edge."""
        return self.base_half - (self.base_half - self.top_half) * (z / self.height)

    def build(self):
        w, t, s = self.width, self.step_t, self.side_t
        dado = wood.dado_depth(s)  # 5mm into a 15mm side
        span = w - 2 * s + 2 * dado  # the steps' length, ends housed
        rail_top = self.height - t - self.rail_gap
        self.rail_y = self.reach(rail_top) - s / 2  # the rail's back face level with the slope at its top
        z_low, z_top = self.lower - t / 2, self.height - t / 2
        z_rail = rail_top - self.rail_h / 2
        kw = dict(base_half=self.base_half, top_half=self.top_half, rise=self.height, board=s,
                  z_low=z_low, z_top=z_top, z_rail=z_rail, y_rail=self.rail_y)
        self.left = Side(**kw).at(-w / 2, 0 * mm)
        self.right = Side(**kw).at(w / 2, 0 * mm, turn=180 * deg)
        self.levels = Datum.offsets(self.origin, [self.lower - t, self.height - t])
        self.step1 = Step(width=span, depth=2 * self.reach(self.lower), thickness=t).on(self.levels[0])
        self.step2 = TopStep(width=span, depth=2 * self.reach(self.height), thickness=t).on(self.levels[1])
        self.rail = Rail(width=span, height=self.rail_h, thickness=s).at(0 * mm, self.rail_y, rail_top - self.rail_h)
        for side, hand in ((self.left, "l"), (self.right, "r")):
            for name, board, why in (
                    ("step1", self.step1, "the lower step is housed: the side carries it and the dado resists racking"),
                    ("step2", self.step2, "the top step is housed, the sides running past it: a loaded board is "
                                           "never in an end rebate"),
                    ("rail", self.rail, "the back rail is housed: it braces the sides against racking")):
                setattr(self, f"{name}_{hand}", wood.dado(side, board, reason=why))

    def checks(self):
        t, span = self.step_t, self.width - 2 * self.side_t + 2 * wood.dado_depth(self.side_t)
        for side in (self.left, self.right):
            for board in (self.step1, self.step2, self.rail):
                yield no_interference(board, side)
        for a, b in ((self.step1, self.step2), (self.step1, self.rail), (self.step2, self.rail)):
            yield no_interference(a, b)
        # tipping: a load standing on a step's front or back edge stays inside the feet by a margin
        yield check("no tipping fore and aft: a load on the top step's edge is 50mm or more inside the feet (typical)",
                    self.base_half - self.reach(self.height) >= self.MARGIN)
        yield check("no tipping fore and aft: a load on the lower step's edge is 50mm or more inside the feet (typical)",
                    self.base_half - self.reach(self.lower) >= self.MARGIN)
        yield check("no tipping sideways: a 100mm shoe at a step's end stands 50mm or more inside the sides' outer faces",
                    self.width / 2 - (span / 2 - self.KID_FOOT / 2) >= self.MARGIN)
        # a step carries a 100kg adult in the middle without sagging more than its span / 300
        for name, step in (("lower", self.step1), ("top", self.step2)):
            net = step.depth - (30 * mm if step is self.step2 else 0 * mm)  # the hand slot's width off the top step
            b_, h_, l_ = net / mm, t / mm, span / mm
            sag = self.LOAD * 9.81 * l_ ** 3 / (48 * self.PINE_E * (b_ * h_ ** 3 / 12))
            yield check(f"the {name} step carries 100kg at mid-span with a sag under span/300 (pine E 9GPa, typical): "
                        f"{sag:.2f}mm of {l_ / self.SAG:.2f}mm", sag <= l_ / self.SAG)
        # the rail sits under the top step and inside the sides' outline at both its edges
        yield check("the back rail is under the top step with a gap for the step's thickness",
                    self.rail_gap > 0 * mm)
        yield check("the back rail's back face is inside the sloping edge at its lower edge too",
                    self.reach(self.height - t - self.rail_gap - self.rail_h) >= self.rail_y + self.side_t / 2)
        # grain and stock
        yield check("the hand slot leaves 25mm or more of step at each end of the slot (typical)",
                    (span - 120 * mm) / 2 >= 25 * mm)


__main_part__ = Stool
