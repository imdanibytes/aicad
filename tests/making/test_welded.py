"""A weldment's steps (`making.as_welded`) and what is machined on it after: the torch's way in, the order, the parts no
seam joins, and the faces a later setup may be placed by."""
import pytest

from aicad import Assembly, Box, Holes, N, Part, build, kN, mm
from aicad.kits import making

HOLDER = ((40 * mm, 60 * mm),)
FACE = making.mill("30mm face mill", d=30 * mm, flute=8 * mm, out=50 * mm, holder=HOLDER, force=200 * N)
BORE = making.twist_drill("20mm boring head", d=20 * mm, flute=20 * mm, out=20 * mm, holder=((16 * mm, 80 * mm),),
                          force=100 * N)


class Plate(Part):
    process = "cut"
    material = "steel_s355"

    def build(self):
        self.plate = Box(120 * mm, 80 * mm, 12 * mm)


class Wall(Part):
    process = "cut"
    material = "steel_s355"

    def build(self):
        self.plate = Box(10 * mm, 80 * mm, 70 * mm)
        self.bore = Holes(20 * mm, at=[(0 * mm, 10 * mm)]).through(self.plate.right)


class Frame(Assembly):
    """Two walls `gap` apart standing on a plate."""

    gap = 80.0

    def build(self):
        self.foot = Plate()
        self.left = Wall().at(-(self.gap / 2 + 5) * mm, 0 * mm, 12 * mm)
        self.right = Wall().at((self.gap / 2 + 5) * mm, 0 * mm, 12 * mm)
        for target in self.to_cut():  # after welding
            of = {} if isinstance(target, Holes) else {"allowance": 2 * mm, "varies": 1 * mm}
            self.machined(target, **of)

    def steps(self):
        foot, left, right = self.foot.plate.top, self.left.plate, self.right.plate
        inner = [making.fillet(f, foot, leg=5 * mm) for f in (left.right, right.left)]
        outer = [making.fillet(f, foot, leg=5 * mm) for f in (left.left, right.right)]
        return [making.weld_step("both walls", adds=(self.foot, self.left, self.right), seams=(*inner, *outer))]

    def setups(self):
        return [making.setup("op10", up="+x", tools=BORE, hold=making.vise(
            self.foot.plate.bottom, self.foot.plate.top, rest=self.foot.plate.left, width=80 * mm, grip=8 * mm,
            force=10 * kN, friction=0.2))]

    def checks(self):
        yield from making.route_ok(self, making.route(
            making.as_welded(making.welding(making.torch("torch"), *self.steps())), *self.setups(), fine=1 * mm))

    def to_cut(self):
        return self.left.bore, self.right.bore


def checked(cls) -> dict:
    got = build(cls(), level="medium")
    return {c.name: c for c in got.checks if not c.name.startswith("build_order")}


def test_a_frame_the_torch_gets_into_and_a_bar_bores_through():
    got = checked(Frame)
    assert {c.status for c in got.values()} == {"pass"} and len(got) == 3, got


class Tight(Frame):
    gap = 20.0


class InOrder(Tight):
    """The left wall is welded on both sides before the right one goes in; the right one's inside is left out."""

    def steps(self):
        foot, left, right = self.foot.plate.top, self.left.plate, self.right.plate
        return [making.weld_step("left", adds=(self.foot, self.left),
                                 seams=[making.fillet(f, foot, leg=5 * mm) for f in (left.left, left.right)]),
                making.weld_step("right", adds=self.right, seams=making.fillet(right.right, foot, leg=5 * mm))]


def test_two_walls_too_near_each_other_are_welded_one_at_a_time():
    got = checked(Tight)["both walls can be welded"]
    assert (got.status, got.code) == ("fail", "weld-not-reached")
    assert "past right: weld it before that goes in" in got.message, got.message
    assert "left.plate.left" not in got.message, got.message  # the outside seams are open
    assert {c.status for c in checked(InOrder).values()} == {"pass"}


class Loose(Frame):
    def steps(self):
        foot, left = self.foot.plate.top, self.left.plate
        return [making.weld_step("walls", adds=(self.foot, self.left, self.right),
                                 seams=making.fillet(left.left, foot, leg=5 * mm))]


class Early(Frame):
    def steps(self):
        foot, left, right = self.foot.plate.top, self.left.plate, self.right.plate
        return [making.weld_step("walls", adds=(self.foot, self.left),
                                 seams=[making.fillet(f, foot, leg=5 * mm) for f in (left.left, right.right)])]


@pytest.mark.parametrize("cls, says", [(Loose, "no weld joins right to the rest"),
                                       (Early, "is welded before right is there")])
def test_a_part_no_step_holds(cls, says):
    got = checked(cls)["walls can be welded"]
    assert got.status == "fail" and says in got.message, got.message


class Turned(Frame):
    """The foot's underside is cut first; then its ends are, from a jaw on `against`."""

    against = "bottom"

    def to_cut(self):
        return self.foot.plate.bottom, self.foot.plate.right, *super().to_cut()

    def setups(self):
        p = self.foot.plate
        other = {"bottom": p.top, "top": p.bottom}[self.against]
        fixed = {"bottom": p.bottom, "top": p.top}[self.against]
        return [making.setup("op10", up="-z", tools=FACE, makes=p.bottom, hold=making.vise(
                    p.front, p.back, rest=(self.left.plate.top, self.right.plate.top), width=100 * mm, grip=74 * mm,
                    height=90 * mm, force=10 * kN, friction=0.2)),
                making.setup("op20", up="+x", tools=(FACE, BORE), hold=making.vise(
                    fixed, other, rest=p.left, width=80 * mm, grip=8 * mm, force=10 * kN, friction=0.2))]


class TurnedRound(Turned):
    against = "top"


@pytest.mark.parametrize("cls, against", [(Turned, {"foot.plate.left"}),
                                          (TurnedRound, {"foot.plate.left", "foot.plate.top"})])
def test_a_setup_placed_by_a_face_never_cut(cls, against):
    """The end faces are off by the raw left end either way; the bores only where the fixed jaw is on the raw top."""
    got = checked(cls)["op20 holds the part"]
    assert got.warns == "rough-datum" and all(a in got.message for a in against), got.message
    assert ("foot.plate.top" in got.message) == ("foot.plate.top" in against), got.message
