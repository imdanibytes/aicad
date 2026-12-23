"""A bent part drilled after it is bent (`making.as_formed`): one drill through both cheeks, so the holes line up
however far the brake leaves the cheeks from true."""
from aicad import Box, Holes, N, Part, build, kN, mm
from aicad.kits import making, sheet

SLIM = ((14 * mm, 60 * mm),)


class Yoke(Part):
    process = "sheet"
    material = "steel"
    out = 90

    def build(self):
        self.base = Box(60 * mm, 50 * mm, 3 * mm)
        self.left = sheet.Flange(self.base.left, height=35 * mm, toward=self.base.top, radius=3 * mm)
        self.right = sheet.Flange(self.base.right, height=35 * mm, toward=self.base.top, radius=3 * mm)
        self.pivot = Holes(10 * mm, at=[(0 * mm, 6 * mm)]).through(self.right.outer)
        self.pivot_far = Holes(10 * mm, at=[(0 * mm, 6 * mm)]).through(self.left.outer)
        self.machined(self.pivot, self.pivot_far)  # after bending

    def checks(self):
        drill = making.twist_drill("10mm drill", d=10 * mm, flute=50 * mm, out=self.out * mm, holder=SLIM, force=600 * N)
        yield from making.route_ok(self, making.route(
            making.as_formed(),
            making.setup("drill", up="+x", tools=drill, hold=making.vise(
                self.base.front, self.base.back, rest=self.left.outer, width=30 * mm, grip=40 * mm, force=4 * kN,
                friction=0.2)), fine=0.5 * mm))


def test_a_yoke_drilled_through_both_cheeks_after_bending():
    got = build(Yoke(), level="medium")
    assert not [d for d in got.diagnostics if d.level == "error"], got.diagnostics
    routed = [c for c in got.checks if c.name in ("every face is made", "drill holds the part")]
    assert [c.status for c in routed] == ["pass", "pass"], routed


def test_a_drill_too_short_for_the_far_cheek():
    got = {c.name: c for c in build(type("Yoke", (Yoke,), {"out": 55})(), level="medium").checks}
    c = got["every face is made"]
    assert c.status == "fail" and "more out of its holder" in c.message, c.message


def test_a_formed_part_that_marks_nothing_to_cut():
    class Bent(Yoke):
        def machined(self, *on):
            """Marks nothing."""

    made = next(c for c in build(Bent(), level="medium").checks if c.name == "every face is made")
    assert made.code == "bad-route" and "nothing is left to cut on" in made.message, made
