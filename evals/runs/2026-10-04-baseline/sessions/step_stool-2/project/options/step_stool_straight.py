"""Option: the same stool with upright sides (no splay), the treads in wood.dado dados. Kept out of parts/
to be compared with the chosen design (`aicad compare`); see parts/step_stool.py."""
from itertools import combinations

from aicad import Assembly, Box, Datum, Extrude, Fillet, Length, Part, Sketch, check, mm, no_interference
from aicad.kits import wood

T = 18 * mm  # every board is 18mm pine
PINE = 0.55  # g/cm3, aicad's pine (its mass over its volume on this model)
CHILD_KG, ADULT_KG = 40, 100
PINE_E = 9000  # N/mm2, Young's modulus of pine along the grain (typical)


class Side(Part):
    """A side board standing on its two feet, modelled as it stands: its
    thickness along x, its outline in y (front to back) and z (up)."""

    process = "none"
    material = "pine"
    depth: Length = 460 * mm  # the floor footprint, front to back
    foot: Length = 60 * mm  # each foot's length
    arch: Length = 130 * mm  # the arch's height between the feet
    step_y: Length = 220 * mm  # where the top step starts
    low_top: Length = 225 * mm  # the lower tread's top
    high_top: Length = 450 * mm  # the top tread's top
    lip: Length = 15 * mm  # the side stands this far above each tread

    def build(self):
        self.plane = Datum.frame(normal="+x")  # u +y, v +z
        d, f, a = self.depth, self.foot, self.arch
        outline = (Sketch.path(start=(0 * mm, 0 * mm))
                   .line_to((f, 0 * mm), key="foot_front")
                   .line_to((f, a)).fillet(10 * mm)
                   .line_to((d - f, a), key="arch").fillet(10 * mm)
                   .line_to((d - f, 0 * mm))
                   .line_to((d, 0 * mm), key="foot_back")
                   .line_to((d, self.high_top + self.lip), key="back")
                   .line_to((self.step_y, self.high_top + self.lip), key="top_lip")
                   .line_to((self.step_y, self.low_top + self.lip), key="riser")
                   .line_to((0 * mm, self.low_top + self.lip), key="low_lip")
                   .close())
        self.panel = Extrude(outline.on(self.plane), T)
        # the feet stand on the floor: it holds the stool up (the floor pushes up on them)
        self.port("floor_front", self.panel.side["foot_front"], load="up")
        self.port("floor_back", self.panel.side["foot_back"], load="up")


class Tread(Part):
    """A step board: x across, y front to back; the top face is stood on."""

    process = "none"
    material = "pine"
    length: Length = 336 * mm  # across, into a dado at each end
    depth: Length = 200 * mm
    slot: Length = 0 * mm  # a hand slot's length; 0: none
    slot_from_back: Length = 28 * mm  # its edge to the tread's back edge

    def build(self):
        self.board = Box(self.length, self.depth, T)
        self.edge = Fillet(3 * mm, edges_between=(self.board.top, self.board.front))
        if self.slot > 0 * mm:  # on the top face, v is +y: toward the back
            at = (0 * mm, self.depth / 2 - self.slot_from_back - 25 * mm / 2)
            self.hand = Extrude(Sketch.slot(self.slot, 25 * mm).on(self.board.top, offset=at), cut=True)
        # a child stands on the top: the tread holds them up (they push down on it)
        self.port("step", self.board.top, load="down")


class Apron(Part):
    """The rail between the sides under the top tread's back edge."""

    process = "none"
    material = "pine"
    length: Length = 336 * mm
    height: Length = 60 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)


class StepStool(Assembly):
    width: Length = 360 * mm  # across, outside the sides
    toe: Length = 40 * mm  # the feet reach this far in front of the lower tread
    lower_depth: Length = 180 * mm
    upper_depth: Length = 200 * mm
    heel: Length = 40 * mm  # and this far behind the top tread
    low_top: Length = 225 * mm  # the lower tread's top
    high_top: Length = 450 * mm  # the top tread's top: the height the user asked for
    lip: Length = 15 * mm
    foot: Length = 60 * mm
    arch: Length = 130 * mm
    apron_h: Length = 60 * mm
    hand_slot: Length = 120 * mm
    joint = "dado"  # the structure; the rebated option subclasses this

    @property
    def depth(self) -> Length:
        return self.toe + self.lower_depth + self.upper_depth + self.heel

    def tread_length(self) -> Length:
        return self.width - 2 * T + 2 * (wood.dado_depth(T) if self.joint == "dado" else wood.rebate_depth(T))

    def build(self):
        W, step_y = self.width, self.toe + self.lower_depth
        side = dict(depth=self.depth, foot=self.foot, arch=self.arch, step_y=step_y, low_top=self.low_top,
                    high_top=self.high_top, lip=self.lip)
        self.left = Side(**side).at(-W / 2, 0 * mm, 0 * mm)
        self.right = Side(**side).at(W / 2 - T, 0 * mm, 0 * mm)
        length = self.tread_length()
        self.lower = Tread(length=length, depth=self.lower_depth).at(
            0 * mm, self.toe + self.lower_depth / 2, self.low_top - T)
        self.upper = Tread(length=length, depth=self.upper_depth, slot=self.hand_slot).at(
            0 * mm, step_y + self.upper_depth / 2, self.high_top - T)
        self.apron = Apron(length=length, height=self.apron_h).at(
            0 * mm, step_y + self.upper_depth - T / 2, self.high_top - T - self.apron_h)
        cut = wood.dado if self.joint == "dado" else wood.rebate
        why = ("the tread is housed in a dado in each side: the side's material under it carries it, glued"
               if self.joint == "dado" else "the tread sits in a rebate across each side's top, glued")
        for name, board in (("lower", self.lower), ("upper", self.upper), ("apron", self.apron)):
            for hand, side_part in (("l", self.left), ("r", self.right)):
                setattr(self, f"{self.joint}_{name}_{hand}", cut(side_part, board, reason=why))

    def checks(self):
        W, D = self.width, self.depth
        for board in (self.lower, self.upper, self.apron):
            for side in (self.left, self.right):
                yield no_interference(board, side)
        yield no_interference(self.upper, self.apron)
        yield no_interference(self.lower, self.apron)
        yield check("two equal rises: the lower tread's top is half the top tread's", self.high_top == 2 * self.low_top)
        yield check("a tread is deep enough for a child's foot, 170mm or more (typical)",
                    min(self.lower_depth, self.upper_depth) >= 170 * mm)
        # tipping: the base's edge against the tread's edge a child may stand on
        yield check("front: the feet reach 30mm or more in front of the lower tread's front edge (assumed margin)",
                    self.toe >= 30 * mm)
        yield check("back: the feet reach 30mm or more behind the top tread's back edge (assumed margin)",
                    self.heel >= 30 * mm)
        yield check("sides: the sides' outer faces stand 15mm or more outside the treads' standing surface (assumed margin)",
                    T >= 15 * mm)
        yield check("a foot is 50mm or more long, so the stool stands on four flat feet", self.foot >= 50 * mm)
        # strength: a tread is a beam between the sides, a point load at mid-span
        span = W - 2 * T
        inertia = (self.upper_depth / mm) * (T / mm) ** 3 / 12  # mm4
        sag = ADULT_KG * 9.81 * (span / mm) ** 3 / (48 * PINE_E * inertia)
        yield check(f"a {ADULT_KG}kg adult at the middle of a tread sags it under 1.5mm "
                    f"(pine E {PINE_E / 1000:.0f}GPa, typical): {sag:.2f}mm", sag < 1.5)
        # weight: the boards' volumes, from the same numbers the model is cut from
        yield check(f"light enough for children to move: the stool weighs 4kg or less (assumed): "
                    f"about {self.estimated_mass_kg():.2f}kg", self.estimated_mass_kg() <= 4.0)

    def estimated_mass_kg(self) -> float:
        """The boards' volume in pine, from the params (mm, then cm3 at 0.55g/cm3)."""
        d, front = self.depth / mm, (self.toe + self.lower_depth) / mm
        side_area = (front * ((self.low_top + self.lip) / mm) + (d - front) * ((self.high_top + self.lip) / mm)
                     - (d - 2 * self.foot / mm) * (self.arch / mm))
        t, length = T / mm, self.tread_length() / mm
        treads = length * t * ((self.lower_depth + self.upper_depth) / mm)
        apron = length * t * (self.apron_h / mm)
        return (2 * side_area * t + treads + apron) / 1000 * PINE / 1000


__main_part__ = StepStool
