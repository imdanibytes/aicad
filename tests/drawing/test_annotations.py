"""M9 Task 2 (spec §1, ISO 128-2, ISO 6410-1): centre lines and cosmetic threads from the `Holes` features and a
clip's mount, in the shop frame: crosses end on, axis lines side on, a bolt circle's pitch circle (not a
rectangle's), a tapped hole's 3/4 circle and side lines; consistent with `project`'s coordinates."""
import math

import pytest

from aicad import M3, M4, M6, Assembly, Box, Holes, Part, build, hole, mm, xyz
from aicad.drawing.model import Arc, Seg
from aicad.drawing.kernel.drawing_views import (
    CENTRE_PAST,
    VIEWS,
    HoleSite,
    annotations,
    hole_sites,
    pitch_circles,
    project,
    shop_body,
    view_annotations,
)
from aicad.hole.kernel.fab_holes import hole_rows
from aicad.kernel.shop_frame import shop_frame
from aicad.kits.wiring import Clip

BC = (25.0, 0.0)  # the bolt circle's centre (part frame), radius 20


class Plate(Part):
    """120 x 80 x 10, centred in x and y, on z=0: the shop frame adds (60, 40, 0)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 10 * mm)
        top = self.body.top
        self.cb = Holes(hole.clearance(M6, seat="counterbore"), at=[xyz(x=-30 * mm, y=-20 * mm)]).through(top)
        self.tap = Holes(hole.tapped(M4), 8 * mm, at=[xyz(x=-30 * mm, y=20 * mm)]).through(top)
        self.bolts = Holes(5 * mm, at=[xyz(x=(BC[0] + 20 * math.cos(math.radians(60 * k))) * mm,
                                           y=(BC[1] + 20 * math.sin(math.radians(60 * k))) * mm)
                                       for k in range(6)]).through(top)
        self.rect = Holes(hole.clearance(M3), at=[xyz(x=sx * 50 * mm, y=sy * 30 * mm)
                                                  for sx in (-1, 1) for sy in (-1, 1)]).through(top)
        self.side = Holes(hole.tapped(M3), 6 * mm, at=[xyz(y=0 * mm, z=5 * mm)]).through(self.body.right)


class WithClip(Assembly):
    def build(self):
        self.plate = Plate()
        self.c = Clip("HT_MB4A", on=self.plate, face="+z", at=xyz(x=-5 * mm, y=-25 * mm), along="x", fix="screw")


@pytest.fixture(scope="module")
def made():
    r = build(WithClip(), checks=False)
    node = r.built.children["plate"]
    frame = shop_frame(node, r.profile)
    return r, node, frame


def shop(x, y):
    return (x + 60.0, y + 40.0)


def crosses(prims, at, tol=1e-6):
    """The centre segments through `at`: {"h": half length, "v": half length}."""
    out = {}
    for p in prims:
        if isinstance(p, Seg) and p.kind == "centre":
            mid = ((p.a[0] + p.b[0]) / 2, (p.a[1] + p.b[1]) / 2)
            if math.dist(mid, at) < tol:
                out["h" if abs(p.a[1] - p.b[1]) < tol else "v"] = math.dist(p.a, p.b) / 2
    return out


def test_the_shop_frame_is_the_plate_as_set_up(made):
    _, _, frame = made
    assert frame.up == "+z" and frame.long == "+x" and frame.shift == pytest.approx((60, 40, 0))


def test_end_on_crosses_reach_past_the_largest_circle(made):
    r, node, frame = made
    top = annotations(node, frame, r.profile, "top")
    seat = hole.clearance(M6, seat="counterbore").resolve("cnc").segments[0].d / 2
    assert seat == 5.5
    assert crosses(top, shop(-30, -20)) == {"h": pytest.approx(seat + CENTRE_PAST), "v": pytest.approx(seat + 2)}
    assert crosses(top, shop(-30, 20)) == {"h": pytest.approx(2 + 2), "v": pytest.approx(4)}  # M4's major: 4
    k0 = shop(BC[0] + 20, BC[1])
    assert crosses(top, k0) == {"h": pytest.approx(2.5 + 2), "v": pytest.approx(4.5)}


def test_a_tapped_holes_three_quarter_circle(made):
    r, node, frame = made
    top = annotations(node, frame, r.profile, "top")
    threads = [p for p in top if p.kind == "thread"]
    assert threads == [Arc(shop(-30, 20), 2.0, 90.0, 360.0, "thread")]
    # the side tap, seen end on from +X (the right view looks -X: +Y right, +Z up): open toward the viewer
    right = annotations(node, frame, r.profile, "right")
    assert [p for p in right if isinstance(p, Arc)] == [Arc((40.0, 5.0), 1.5, 90.0, 360.0, "thread")]
    # from the far side (left), a blind thread is hidden
    left = annotations(node, frame, r.profile, "left")
    assert [p for p in left if isinstance(p, Arc)] == [Arc((-40.0, 5.0), 1.5, 90.0, 360.0, "hidden")]


def test_side_on_axis_lines_and_thread_lines(made):
    r, node, frame = made
    front = annotations(node, frame, r.profile, "front")
    x = shop(-30, 20)[0]
    axis = [p for p in front if isinstance(p, Seg) and p.kind == "centre" and p.a[0] == p.b[0] == x]
    # the counterbore at x=30 and the tap at x=30 share the line in front: two axis lines, the tap's 8 deep
    assert sorted((p.a[1], p.b[1]) for p in axis) == [pytest.approx((-2.0, 12.0)), pytest.approx((0.0, 12.0))]
    hid = sorted((p.a, p.b) for p in front if p.kind == "hidden")
    side = [((114.0, 3.5), (114.0, 6.5)), ((114.0, 3.5), (120.0, 3.5)), ((114.0, 6.5), (120.0, 6.5))]  # the side tap
    assert hid == [((28.0, 2.0), (28.0, 10.0)), ((28.0, 2.0), (32.0, 2.0)), ((32.0, 2.0), (32.0, 10.0))] + side
    sect = view_annotations(hole_sites(node, frame, r.profile), "front", sectioned=True)
    kinds = sorted(p.kind for p in sect if isinstance(p, Seg) and {p.a[0], p.b[0]} & {28.0, 32.0})
    assert kinds == ["thread", "thread", "visible"]
    assert not [p for p in annotations(node, frame, r.profile, "front", hidden=False) if p.kind == "hidden"]


def test_a_bolt_circle_gets_its_pitch_circle_and_a_rectangle_none(made):
    r, node, frame = made
    sites = hole_sites(node, frame, r.profile)
    pcs = pitch_circles(sites)
    assert [(pc.feature, pc.radius) for pc in pcs] == [("with_clip.plate.bolts", pytest.approx(20))]
    top = view_annotations(sites, "top")
    assert Arc(shop(*BC), 20.0, 0.0, 360.0, "centre") in [
        Arc(tuple(round(c, 6) for c in p.c), round(p.r, 6), p.a0, p.a1, p.kind) for p in top if isinstance(p, Arc)]
    front = view_annotations(sites, "front")
    assert not [p for p in front if isinstance(p, Arc)]  # a pitch circle is drawn end on only


def test_iso_draws_no_centre_lines(made):
    r, node, frame = made
    assert annotations(node, frame, r.profile, "iso") == []


def test_the_crosses_sit_on_the_projected_holes(made):
    r, node, frame = made
    v = project(shop_body(node, r.profile, frame), *VIEWS["top"], name="top")
    circles = {(round(p.c[0], 6), round(p.c[1], 6)) for p in v.prims if isinstance(p, Arc) and p.kind == "visible"}
    for k in range(6):
        c = shop(BC[0] + 20 * math.cos(math.radians(60 * k)), BC[1] + 20 * math.sin(math.radians(60 * k)))
        assert (round(c[0], 6), round(c[1], 6)) in circles


def test_a_clip_mount_gets_a_cross(made):
    r, node, frame = made
    rows, _ = hole_rows(node, frame, r.profile, {}, assembly=r.built)
    [mount] = [row for row in rows if row.feature.endswith("mount")]
    top = annotations(node, frame, r.profile, "top", assembly=r.built)
    got = crosses(top, (mount.x, mount.y))
    assert set(got) == {"h", "v"} and got["h"] > CENTRE_PAST
    assert crosses(annotations(node, frame, r.profile, "top"), (mount.x, mount.y)) == {}


def _sites(points, feature="p.holes"):
    return [HoleSite(feature, (x, y, 0.0), (0.0, 0.0, -1.0), 1.6, 5.0, True, group=(feature, (0.0, 0.0, -1.0), 0.0))
            for x, y in points]


@pytest.mark.parametrize("n", [3, 5, 6, 8])
def test_three_or_five_and_more_evenly_spaced_holes_get_a_pitch_circle(n):
    pts = [(10 + 25 * math.cos(2 * math.pi * k / n), 7 + 25 * math.sin(2 * math.pi * k / n)) for k in range(n)]
    [pc] = pitch_circles(_sites(pts))
    assert pc.radius == pytest.approx(25) and pc.centre == pytest.approx((10, 7, 0))


@pytest.mark.parametrize("half", [15.5, 47.14 / 2])  # a NEMA 17 and the router's NEMA 23 (47.14mm) square
def test_a_square_of_four_holes_gets_no_pitch_circle(half):
    square = [(sx * half, sy * half) for sx in (-1, 1) for sy in (-1, 1)]
    assert pitch_circles(_sites(square)) == []
    four_on_an_arc = [(25 * math.cos(math.radians(a)), 25 * math.sin(math.radians(a))) for a in (0, 30, 60, 90)]
    assert pitch_circles(_sites(four_on_an_arc)) == []  # four: `Holes` records no polar layout


def test_five_along_an_arc_get_a_pitch_circle():
    pts = [(25 * math.cos(math.radians(a)), 25 * math.sin(math.radians(a))) for a in (0, 30, 60, 90, 120)]
    [pc] = pitch_circles(_sites(pts))
    assert pc.radius == pytest.approx(25)
