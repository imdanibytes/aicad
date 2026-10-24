"""W3 Task 11 (the router's X switch): build_order drives each step's screws with the tool the model's own `reach`
gives their holes. Before, it took each screw's own tool (`tool_for`: a straight hex key), so a screw the model reaches
with a ball-end key under an overhang (the router's X switch under X's beam) was blocked in every order, though
`reach` passed it."""
from aicad import M3, Assembly, Box, Datum, Holes, Part, Pose, ball_key, build, build_order, hole, mm, reach, xyz


class Hooded(Part):
    """A 120 x 60 x 10 plate (top at z 0), an M3 tap at its middle, and a hood over it: a column at x -50 and a
    beam from it to x 3 at z 25 to 30, over the tap's axis."""

    def build(self):
        self.plate = Box(120 * mm, 60 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.column = Box(10 * mm, 20 * mm, 30 * mm).at(-50 * mm, 0 * mm, 0 * mm)
        self.beam = Box(58 * mm, 20 * mm, 5 * mm).at(-26 * mm, 0 * mm, 25 * mm)
        self.deck = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.tap = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.deck)


class Tab(Part):
    """20 x 20 x 5 on the plate's middle, an M3 through it into the tap, under the hood."""

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 5 * mm)
        self.screw = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class Rig(Assembly):
    tool = None
    hood = Hooded

    def build(self):
        self.base = self.hood()
        self.tab = Tab().at(Pose(0 * mm, 0 * mm, 0 * mm))

    def checks(self):
        yield reach(self.tab.screw) if self.tool is None else reach(self.tab.screw, tool=self.tool)
        yield build_order(self)


class BallRig(Rig):
    tool = ball_key()


def _checks(cls):
    r = build(cls(), deferred=True)
    return {c.name.split("(")[0]: c for c in r.checks}


def test_a_straight_key_is_blocked_by_the_hood_in_reach_and_in_the_order():
    c = _checks(Rig)
    assert not c["reach"].passed and "blocked" in c["reach"].message, c["reach"].message
    assert not c["build_order"].passed and "tab" in c["build_order"].message, c["build_order"].message


def test_the_ball_key_reach_gives_is_the_one_the_order_drives_with():
    c = _checks(BallRig)
    assert c["reach"].passed, c["reach"].message
    assert c["build_order"].passed, c["build_order"].message
    lines = [x for x in c["build_order"].message.splitlines() if x[:2].strip().isdigit()]
    assert [x.split()[1] for x in lines] == ["base", "tab"], c["build_order"].message
