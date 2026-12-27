"""A small box with a lid that snaps on, both printed in resin flat on the plate, with no supports.

Two clips hang from the lid just inside the box's end walls. Each hook rides down its wall and springs out into a groove.
A pull on the lid's edge brings it out again: the hooks lean 45deg on the way out.

- Every slope that hangs over is 45deg, so nothing needs a support: the box prints on its floor, the lid on its top.
- A box printed on its floor hangs open end down, a suction cup: each lift would pull on the resin shut inside. The slots
  at the foot of the end walls let it breathe.
- The clips are long and thin enough to bend by their hook at about a third of what the resin bears.

`Opened` and `Closed` ask what it takes to open and to close, of a 1mm slice of one clip and its wall: the box has 24 of them.
Each takes most of an hour on four cores.

    uv run aicad build examples/snap_box/parts/snap_box.py
    uv run aicad build examples/snap_box/parts/snap_box.py --part Opened --level heavy
"""
from math import radians, tan

from aicad import (Assembly, Chamfer, Datum, Extrude, Fillet, Length, N, Part, Sim, Sketch, given, limit, mm,
                   no_interference)
from aicad.kits import overload, resin, slicing

LONG, WIDE, DEEP = 60 * mm, 40 * mm, 25 * mm  # inside
WALL = 2.6 * mm
FLOOR = 5.5 * mm  # the notches under it are 3.5mm high, and a screwdriver lifts by what is over them
LID = 4 * mm  # its own notches are 2mm
EDGE = 1.2 * mm  # how far the lid stands past the box all round, for a fingernail
GAP = 0.15 * mm  # between the lid's clips and lips, and the walls beside them
CLIP = 12 * mm  # how wide a clip is
THICK = 1.6 * mm  # and how thick
REACH = 14 * mm  # from the lid down to where its hook begins
CATCH = 0.8 * mm  # how far the hook goes into the wall
PLAY = 0.05 * mm  # between the hook and the groove's slope, once home
BEVEL = 0.7 * mm  # round what lies on the plate: the first layers swell
ROUND = 0.3 * mm  # what slides over an edge
EASED = 0.4 * mm  # and those edges
SLICE = 1 * mm  # of a clip's width, solved
LEAD = tan(radians(30))
END = LONG / 2  # where an end wall's inside is
HOME = REACH + GAP - PLAY  # from the rim down to the groove's edge
LOOSE = 0.6 * mm  # past each side of a clip, in its groove


def rounded(long: Length, wide: Length, r: Length) -> Sketch:
    x, y = long / 2, wide / 2
    return (Sketch.path((-x, -y)).line_to((x, -y)).fillet(r).line_to((x, y)).fillet(r).line_to((-x, y)).fillet(r)
            .line_to((-x, -y)).close(fillet=r))


def ahead(y: Length) -> Datum:
    """A plane across y, that an outline drawn in x and z is extruded from, toward -y."""
    return Datum.frame(at=(0 * mm, y, 0 * mm), normal="-y")


def vent() -> Sketch:
    """A slot's outline, its foot on the floor and its roof at 45deg."""
    return (Sketch.path((-3 * mm, 0 * mm)).line_to((3 * mm, 0 * mm)).line_to((3 * mm, 0.5 * mm)).line_to((0.6 * mm, 2.9 * mm))
            .line_to((-0.6 * mm, 2.9 * mm)).line_to((-3 * mm, 0.5 * mm)).close())


class Case(Part):
    """The box, its floor on the plate."""

    def build(self):
        rim = FLOOR + DEEP
        self.block = Extrude(rounded(LONG + 2 * WALL, WIDE + 2 * WALL, 4 * mm), rim)
        self.hollow = Extrude(rounded(LONG, WIDE, 4 * mm - WALL).on(self.block.end), DEEP, cut=True)
        self.pry = resin.PryNotch(self.block.start, self.block.side[0])  # for a screwdriver
        self.foot = Chamfer(BEVEL, edges_of=self.block.start)
        self.lead = Chamfer(1 * mm, edges_between=(self.block.end, self.hollow.side))  # lets the lid find its way in
        self.beside = ahead(-CLIP / 2 - LOOSE)  # a cut runs in, toward +y
        self.right_mid = Datum.frame(at=(END - 1 * mm, 0 * mm, FLOOR), normal="-x")
        self.left_mid = Datum.frame(at=(1 * mm - END, 0 * mm, FLOOR), normal="+x")
        self.groove_right, self.groove_left = (self.groove(side, rim) for side in (1, -1))
        self.vent_right, self.vent_left = (Extrude(vent().on(at), WALL + 2 * mm, cut=True) for at in (self.right_mid, self.left_mid))
        # what the hooks ride over
        self.rim_edge = Fillet(EASED, edges_between=(self.lead.faces, self.hollow.side))
        self.right_edge = Fillet(EASED, edges_between=(self.groove_right.side[2], self.hollow.side))
        self.left_edge = Fillet(EASED, edges_between=(self.groove_left.side[2], self.hollow.side))
        self.port("floor", self.block.start)
        self.port("rim", self.block.end)

    def checks(self):
        yield slicing.prints_ok(self, supports="none")

    def groove(self, side: int, rim: Length) -> Extrude:
        """The groove in one end wall: a slope the hook pulls against, and room for the hook."""
        top, deep = rim - HOME, CATCH + 0.3 * mm
        low = top - 4 * mm
        inside = END - 1 * mm  # out in the hollow, so the cut starts in the open
        line = (Sketch.path((side * inside, low)).line_to((side * (END + deep), low)).line_to((side * (END + deep), top - deep))
                .line_to((side * END, top)).line_to((side * inside, top)).close())
        return Extrude(line.on(self.beside), CLIP + 2 * LOOSE, cut=True)


class Lid(Part):
    """The lid, its top on the plate; drawn as it sits, its underside on the rim at z = 0."""

    print_direction = (0, 0, -1)

    def build(self):
        self.plate = Extrude(rounded(LONG + 2 * (WALL + EDGE), WIDE + 2 * (WALL + EDGE), 4 * mm + EDGE), LID)
        self.pry = resin.PryNotch(self.plate.end, self.plate.side[0])  # for a screwdriver
        self.top_edge = Chamfer(BEVEL, edges_of=self.plate.end)
        self.beside = ahead(CLIP / 2)
        self.lips_from = Datum.frame(at=(-20 * mm, 0 * mm, 0 * mm), normal="+x")
        self.clip_right, self.clip_left = (self.clip(side) for side in (1, -1))
        self.lip_back, self.lip_front = (self.lip(side) for side in (1, -1))
        self.port("under", self.plate.start)
        self.port("top", self.plate.end)

    def checks(self):
        yield slicing.prints_ok(self, supports="none")

    def clip(self, side: int) -> Extrude:
        out, into = END - GAP, END - GAP - THICK
        tip = out + CATCH + GAP  # as far into the wall as CATCH says
        back = -(REACH + CATCH + GAP)
        front = back - 0.6 * mm
        end = front - (CATCH + GAP + 0.4 * mm) / LEAD
        line = (Sketch.path((side * (into - 1.2 * mm), 0.5 * mm)).line_to((side * (into - 1.2 * mm), 0 * mm))
                .line_to((side * into, 0 * mm)).fillet(1.2 * mm - 0.01 * mm).line_to((side * into, end)).fillet(ROUND)
                .line_to((side * (out - 0.4 * mm), end)).fillet(ROUND).line_to((side * tip, front)).fillet(ROUND)
                .line_to((side * tip, back)).fillet(ROUND).line_to((side * out, -REACH)).fillet(ROUND)
                .line_to((side * out, 0 * mm)).fillet(0.7 * mm).line_to((side * (out + 0.75 * mm), 0 * mm))
                .line_to((side * (out + 0.75 * mm), 0.5 * mm)).close())
        return Extrude(line.on(self.beside), CLIP)

    def lip(self, side: int) -> Extrude:
        """A lip along a long wall, that keeps the lid from sliding about."""
        out, into = WIDE / 2 - GAP, WIDE / 2 - GAP - 1.6 * mm
        line = (Sketch.path((side * into, 0.5 * mm)).line_to((side * into, -3 * mm)).line_to((side * (out - 0.5 * mm), -3 * mm))
                .line_to((side * out, -2.5 * mm)).line_to((side * out, 0.5 * mm)).close(key="root"))
        return Extrude(line.on(self.lips_from), 40 * mm)


class SnapBox(Assembly):
    """The box shut."""

    lifted: Length = 0 * mm

    def build(self):
        self.case = Case()
        self.lid = Lid().at(0 * mm, 0 * mm, FLOOR + DEEP + self.lifted)

    def checks(self):
        yield no_interference(self.case, self.lid)


class CaseEnd(Case):
    """What the analyses read of the box: a slice of the wall behind a clip, held by its outside. Held so, it gives less than
    the whole wall does, so the forces and the clip's bending come out a little high."""

    def build(self):
        super().build()
        piece(self, FLOOR + 6 * mm, FLOOR + DEEP + 1 * mm, SLICE)
        self.port("outside", self.block.side[1])

    def checks(self):
        return ()  # never printed: only solved


class LidEnd(Lid):
    """And of the lid: the same slice of a clip, which is alike all across, and the end it hangs from."""

    def build(self):
        super().build()
        piece(self, -20 * mm, LID + 1 * mm, SLICE)

    def checks(self):
        return ()  # never printed: only solved


def piece(part, low: Length, high: Length, wide: Length) -> None:
    """Keeps of `part` what lies past x = 24mm, from y = 0 to `wide` and from `low` to `high`; ports its cuts across y."""
    part.over = Datum.frame(at=(0 * mm, 0 * mm, high), normal="+z")
    part.sill = Datum.frame(at=(0 * mm, 0 * mm, low), normal="+z")
    deep = high - low + 20 * mm
    if low > 0 * mm:
        part.below = Extrude(Sketch.rect(100 * mm, 100 * mm).on(part.sill), 20 * mm, cut=True)
    part.inboard = Extrude(Sketch.rect(74 * mm, 100 * mm).on(part.over, offset=(-13 * mm, 0 * mm)), deep, cut=True)
    part.half = Extrude(Sketch.rect(30 * mm, 50 * mm).on(part.over, offset=(38 * mm, -25 * mm)), deep, cut=True)
    part.past = Extrude(Sketch.rect(30 * mm, 50 * mm).on(part.over, offset=(38 * mm, wide + 25 * mm)), deep, cut=True)
    part.port("at_y", part.half.side["+v"])
    part.port("at_wide", part.past.side["-v"])


class Opened(Assembly):
    """The lid pulled off by its top. The forces are of 1mm of a clip: the box takes 24 times as much."""

    lifted: Length = 0 * mm
    goes: Length = 1.4 * mm

    def build(self):
        self.case = CaseEnd()
        self.lid = LidEnd().at(0 * mm, 0 * mm, FLOOR + DEEP + self.lifted)
        self.limits()

    def limits(self):  # 5N for the whole lid, which keeps it on with half a kilogram inside, to 24N
        limit(self, "push_peak", at_least=0.21 * N, at_most=1 * N)
        limit(self, "push_used", at_most=0.6)  # of 51MPa: the least figure given for this resin is 39

    def sims(self):
        yield Sim("moved", given(self.lid.top, moved=(0 * mm, 0 * mm, self.goes)))

    def checks(self):
        yield overload.push(self.lid, self.case, held=[self.case.outside], friction=0.3,
                            mirrors=[self.lid.at_y, self.lid.at_wide, self.case.at_y, self.case.at_wide])


class Closed(Opened):
    """The lid pressed down, from where its hooks meet the rim until its hooks are past the rim."""

    lifted: Length = 16.2 * mm
    goes: Length = -2.6 * mm

    def limits(self):
        limit(self, "push_peak", at_most=1 * N)
        limit(self, "push_used", at_most=0.6)  # of 51MPa: the least figure given for this resin is 39


__main_part__ = SnapBox
