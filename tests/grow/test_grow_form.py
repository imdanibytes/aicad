"""The grown body's forms (`aicad.core.grow_form`, plan T2) on hand-made layouts: a two-member V and a five-member
cap-like arch, drawn soft, boxy and smooth. The shared cases and the region's checks live here; the fuzz tests in
`test_fuzz_grow_form.py` use them."""
import math

import numpy as np
import pytest
import shapely
from shapely.geometry import Polygon
from shapely.ops import unary_union

from aicad.core.grow_form import FORMS, TOL, GrowFormError, Loop, Region, draw, loop_points, region_polygon
from aicad.core.grow_layout import Brief2D, Layout, Member
from aicad.core.grow_rules import GrowRules


def member(a, b, width, force=1000.0) -> Member:
    return Member(a=tuple(a), b=tuple(b), force=force, forces=(force,), width=width)


def layout_of(*members) -> Layout:
    return Layout(members=tuple(members), volume=0.0, envelope_volume=0.0, residual=0.0)


def brief_of(space, keep=(), avoid=()) -> Brief2D:
    return Brief2D(space=tuple(space), keep=tuple(keep), avoid=tuple(avoid), cases=(), supports=(), thickness=10.0)


def square(cx, cy, h):
    return [(cx - h, cy - h), (cx + h, cy - h), (cx + h, cy + h), (cx - h, cy + h)]


def circle(cx, cy, r, n=96):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def v_case():
    """An A-frame: two members from bottom bosses up to a loaded top boss, at 45 and 135deg."""
    space = [[(0, 0), (100, 0), (100, 60), (0, 60)]]
    keeps = [square(10, 10, 6), square(90, 10, 6), square(50, 50, 6)]
    lay = layout_of(member((10, 10), (50, 50), 8, -900), member((90, 10), (50, 50), 8, -900))
    return lay, brief_of(space, keeps)


def arch_case():
    """A main-bearing-cap-like arch: bolt bosses flush with the joint face, a half ring round the bore notch, legs at
    45 and 135deg up from the bosses to a top chord, and two posts down from the chord to the ring, so the arch
    encloses three openings."""
    bore = [(60 + 25 * math.cos(math.pi * k / 48), 25 * math.sin(math.pi * k / 48)) for k in range(49)]
    # the bore runs from (85, 0) over the top to (35, 0); reversed, the loop runs counter-clockwise
    outer = [(0, 0), (35, 0)] + bore[1:-1][::-1] + [(85, 0), (120, 0), (120, 60), (0, 60)]
    ring = ([(60 + 34 * math.cos(math.pi * k / 48), 34 * math.sin(math.pi * k / 48)) for k in range(49)]
            + [(60 + 25 * math.cos(math.pi * k / 48), 25 * math.sin(math.pi * k / 48)) for k in range(48, -1, -1)])
    keeps = [[(8, 0), (32, 0), (32, 18), (8, 18)], [(88, 0), (112, 0), (112, 18), (88, 18)], ring]
    lay = layout_of(
        member((20, 18), (48, 46), 8, -1500), member((48, 46), (72, 46), 6, 1100),
        member((72, 46), (100, 18), 8, -1500), member((48, 46), (48, 30), 5, -400),
        member((72, 46), (72, 30), 5, -400))
    return lay, brief_of([outer], keeps)


def rules_of(**kw) -> GrowRules:
    base = {"min_member": 5.0, "min_gap": 6.0, "inside_r": 2.0, "outside_r": 1.5}
    base.update(kw)
    return GrowRules(**base)


# --- the region's checks (used by the fuzz tests too) -------------------------------------------------------------


def allowed_of(brief):
    space = Polygon(brief.space[0], list(brief.space[1:])).buffer(0)
    avoid = unary_union([Polygon(a).buffer(0) for a in brief.avoid]) if brief.avoid else None
    return space if avoid is None else space.difference(avoid)


def forced_of(brief):
    allowed = allowed_of(brief)
    return unary_union([allowed.boundary, *[Polygon(k).buffer(0).boundary for k in brief.keep]])


def check_loops(region: Region):
    """Each loop closed (segments end to start), outer loops counter-clockwise, holes clockwise."""
    for loops, ccw in ((region.outer, True), (region.holes, False)):
        for loop in loops:
            segs = loop.segments
            assert segs
            if len(segs) == 1 and segs[0][0] == "spline":
                assert segs[0][2] is True
            else:
                for s, t in zip(segs, segs[1:] + segs[:1]):
                    assert math.dist(end(s), start(t)) < 1e-6, (s, t)
            ring = Polygon(loop_points(loop, 0.2))
            assert ring.exterior.is_ccw == ccw


def start(seg):
    return seg[1][0] if seg[0] == "spline" else seg[1]


def end(seg):
    return seg[1][-1] if seg[0] == "spline" else seg[2]


def check_region(region: Region, lay: Layout, brief: Brief2D, rules: GrowRules):
    """Inside the space and out of every avoid, every keep contained (to TOL), one piece, openings ruled."""
    check_loops(region)
    assert len(region.outer) == 1
    poly = region_polygon(region, 0.02)
    assert poly.is_valid
    allowed = allowed_of(brief)
    assert allowed.buffer(TOL).contains(poly), poly.difference(allowed).area
    for k in brief.keep:
        assert poly.buffer(TOL).contains(Polygon(k).buffer(0))
    forced = forced_of(brief)
    for h in region.holes:
        hole = Polygon(loop_points(h, 0.02))
        assert rules.hollows != "refused" or hole.distance(forced) < 0.05, "a closed opening left when refused"
        if hole.distance(forced) < 0.05:
            continue  # the space's or an avoid's own opening
        g = rules.min_gap / 2 - 0.02
        if g > 0:
            left = hole.difference(hole.buffer(-g).buffer(g))
            assert left.area <= 0.02 * hole.length, f"an opening under min_gap {rules.min_gap} across"


def tangent(seg, at_end: bool) -> np.ndarray:
    if seg[0] == "line":
        d = np.subtract(seg[2], seg[1])
    elif seg[0] == "arc":
        p = seg[2] if at_end else seg[1]
        r = np.subtract(p, seg[3])
        d = np.array([-r[1], r[0]]) if seg[4] else np.array([r[1], -r[0]])
    else:
        pts = np.array(seg[1])
        d = pts[-1] - pts[-2] if at_end else pts[1] - pts[0]
    return d / np.linalg.norm(d)


def inside_corners(region: Region, brief: Brief2D):
    """(radius, where) of each inside corner's arc (a clockwise arc: the region is on the left) not on the space's,
    an avoid's or a keep's outline, nor under 1mm long (a few of the booleans' vertices fix such an arc's radius
    only to some percent: `cutter_misses` judges those)."""
    forced = forced_of(brief)
    out = []
    for loop in (*region.outer, *region.holes):
        for s in loop.segments:
            if s[0] == "arc" and not s[4]:
                pts = loop_points(Loop((s,)), 0.02)
                if len(pts) * 0.02 < 1.0:
                    continue
                mid = pts[len(pts) // 2]
                if forced.distance(shapely.Point(mid)) > 0.02:
                    out.append((math.dist(s[1], s[3]), mid))
    return out


def cutter_misses(region: Region, brief: Brief2D, radius: float) -> float:
    """The area (mm^2) a cutter of `radius` could not reach from outside the region, away from the space's and the
    avoids' outlines: what closing the region by that radius adds inside the allowed area. An inside corner under
    the radius (a sharp one, or an arc too tight) leaves some; a kink a ball of the radius touches leaves none."""
    if radius <= 0:
        return 0.0
    poly = region_polygon(region, 0.02)
    added = poly.buffer(radius, quad_segs=32).buffer(-radius, quad_segs=32).difference(poly)
    return added.intersection(allowed_of(brief).buffer(-0.05)).area


def straight_off_directions(region: Region, brief: Brief2D, directions, chamfer=0.0):
    """Lines (not on a forced outline, not a chamfer) more than 1deg off every allowed direction."""
    forced = forced_of(brief)
    bad = []
    for loop in (*region.outer, *region.holes):
        for s in loop.segments:
            if s[0] != "line":
                continue
            length = math.dist(s[1], s[2])
            mid = np.add(s[1], s[2]) / 2
            if length < 0.1 or (chamfer and length <= 2 * chamfer + 0.05):  # under 0.1: a fit's crumb at a kink
                continue
            if forced.distance(shapely.Point(mid)) <= 0.02:
                continue
            ang = math.degrees(math.atan2(s[2][1] - s[1][1], s[2][0] - s[1][0])) % 180
            if min(min(abs(ang - d) % 180, 180 - abs(ang - d) % 180) for d in directions) > 1.0:
                bad.append((ang, s))
    return bad


# --- unit tests --------------------------------------------------------------------------------------------------


def kinds(region):
    return {s[0] for loop in (*region.outer, *region.holes) for s in loop.segments}


@pytest.mark.parametrize("case", [v_case, arch_case])
@pytest.mark.parametrize("form", sorted(FORMS))
def test_every_form_draws_a_sound_region(case, form):
    lay, brief = case()
    rules = rules_of()
    region = draw(lay, brief, rules, form)
    check_region(region, lay, brief, rules)


@pytest.mark.parametrize("case", [v_case, arch_case])
def test_soft_is_lines_and_arcs_with_round_inside_corners(case):
    lay, brief = case()
    rules = rules_of(inside_r=2.0)
    region = draw(lay, brief, rules, "soft")
    assert kinds(region) == {"line", "arc"}
    corners = inside_corners(region, brief)
    assert corners, "a V has inside corners"
    assert min(r for r, _ in corners) >= 2 * rules.inside_r - TOL
    assert cutter_misses(region, brief, 2 * rules.inside_r - 0.05) < 0.01
    # arcs rebuilt, not a polyline: few segments
    assert sum(len(loop.segments) for loop in (*region.outer, *region.holes)) < 80


def cut_case():
    """A member run out through the space's edge from a boss: cut there, with two outside corners."""
    lay = layout_of(member((10, 20), (100, 20), 8))
    return lay, brief_of([[(0, 0), (100, 0), (100, 40), (0, 40)]], [square(10, 20, 6)])


def test_soft_rounds_outside_corners():
    lay, brief = cut_case()
    region = draw(lay, brief, rules_of(outside_r=2.0), "soft")
    convex = [s for s in region.outer[0].segments if s[0] == "arc" and s[4]]
    assert all(math.dist(s[1], s[3]) >= 2.0 - TOL for s in convex)
    cut = [s for s in convex if max(s[1][0], s[2][0]) > 99.9]
    assert len(cut) == 2 and all(math.dist(s[1], s[3]) == pytest.approx(2.0, abs=TOL) for s in cut)


@pytest.mark.parametrize("case", [v_case, arch_case])
def test_boxy_keeps_the_members_directions(case):
    lay, brief = case()
    rules = rules_of(directions=(0.0, 45.0, 90.0, 135.0), outside_r=0.0)
    region = draw(lay, brief, rules, "boxy")
    assert straight_off_directions(region, brief, rules.directions) == []
    assert all(r >= rules.inside_r - TOL for r, _ in inside_corners(region, brief))
    assert cutter_misses(region, brief, rules.inside_r - 0.05) < 0.01
    assert not [s for s in region.outer[0].segments if s[0] == "arc" and s[4]], "outside corners stay sharp"


def test_boxy_chamfers_outside_when_asked():
    lay, brief = cut_case()
    sharp = draw(lay, brief, rules_of(outside_r=0.0), "boxy")
    chamfered = draw(lay, brief, rules_of(outside_r=1.5), "boxy")
    assert region_polygon(chamfered).area < region_polygon(sharp).area
    chamfers = [s for s in chamfered.outer[0].segments if s[0] == "line" and s[1][0] > 98
                and math.dist(s[1], s[2]) == pytest.approx(1.5 * math.sqrt(2), abs=TOL)]
    assert len(chamfers) == 2
    assert kinds(chamfered) <= {"line", "arc"}


@pytest.mark.parametrize("case", [v_case, arch_case])
def test_smooth_is_splines_with_crisp_keeps(case):
    lay, brief = case()
    region = draw(lay, brief, rules_of(), "smooth")
    assert "spline" in kinds(region)
    # the keeps' faces on the outline stay exact
    assert kinds(region) & {"line", "arc"}


def test_smooth_free_loop_is_one_periodic_spline():
    lay = layout_of(member((20, 30), (80, 30), 8), member((50, 30), (50, 50), 6))
    space = [[(0, 0), (100, 0), (100, 70), (0, 70)]]
    region = draw(lay, brief_of(space), rules_of(), "smooth")
    assert len(region.outer[0].segments) == 1
    seg = region.outer[0].segments[0]
    assert seg[0] == "spline" and seg[2] is True
    check_region(region, lay, brief_of(space), rules_of())


def test_smooth_tapers_toward_the_joints():
    lay = layout_of(member((10, 30), (50, 30), 12), member((50, 30), (90, 30), 6))
    space = [[(0, 0), (100, 0), (100, 60), (0, 60)]]
    p = region_polygon(draw(lay, brief_of(space), rules_of(), "smooth"))
    def width(x):
        return p.intersection(shapely.LineString([(x, 0), (x, 60)])).length
    assert width(55) > width(75) >= 6 - TOL


def test_arch_openings_follow_the_hollow_rule():
    lay, brief = arch_case()
    free = draw(lay, brief, rules_of(hollows="free", min_gap=2.0), "soft")
    refused = draw(lay, brief, rules_of(hollows="refused"), "soft")
    assert free.holes, "the arch encloses openings"
    assert not refused.holes
    check_region(refused, lay, brief, rules_of(hollows="refused"))
    assert region_polygon(refused).area > region_polygon(free).area


def test_two_pieces_are_named():
    lay = layout_of(member((10, 10), (30, 10), 6), member((70, 10), (90, 10), 6))
    brief = brief_of([[(0, 0), (100, 0), (100, 40), (0, 40)]])
    with pytest.raises(GrowFormError, match="2 pieces.*members \\[0\\].*members \\[1\\]") as err:
        draw(lay, brief, rules_of(), "soft")
    assert err.value.code == "grow-pieces"


def test_avoid_is_cut_out_and_keeps_must_clear_it():
    lay, brief = v_case()
    cut = brief_of(brief.space, brief.keep, [circle(36, 22, 6.5)])
    for form in FORMS:
        region = draw(lay, cut, rules_of(), form)
        check_region(region, lay, cut, rules_of())
        assert region_polygon(region).area < region_polygon(draw(lay, brief, rules_of(), form)).area
    bad = brief_of(brief.space, brief.keep, [circle(10, 10, 3)])
    with pytest.raises(GrowFormError, match="keep\\[0\\]"):
        draw(lay, bad, rules_of(), "soft")


def test_unknown_form_names_the_forms():
    lay, brief = v_case()
    with pytest.raises(GrowFormError, match="boxy, smooth, soft"):
        draw(lay, brief, rules_of(), "gothic")


def test_deterministic():
    lay, brief = arch_case()
    for form in FORMS:
        assert draw(lay, brief, rules_of(), form) == draw(lay, brief, rules_of(), form)
