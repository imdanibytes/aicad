"""The grown body's forms (`aicad.kits.grown.kernel.form`, plan T2) on hand-made layouts: a two-member V and a five-member
cap-like arch, drawn soft, boxy and smooth. The shared cases and the region's checks live here; the fuzz tests in
`test_fuzz_grow_form.py` use them."""
import math

import numpy as np
import pytest
import shapely
from shapely.geometry import Polygon
from shapely.ops import unary_union

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D, GrowFormError, GrownLoop, GrownMember, Layout, Region
from aicad.kits.grown.kernel import form
from aicad.kits.grown.kernel.form import FORMS, TOL, draw, loop_points, region_polygon


def member(a, b, width, force=1000.0) -> GrownMember:
    return GrownMember(a=tuple(a), b=tuple(b), force=force, forces=(force,), width=width)


def layout_of(*members) -> Layout:
    return Layout(members=tuple(members), volume=0.0, envelope_volume=0.0, residual=0.0)


def brief_of(space, keep=(), avoid=(), cases=(), supports=()) -> Brief2D:
    return Brief2D(space=tuple(space), keep=tuple(keep), avoid=tuple(avoid), cases=tuple(cases),
                   supports=tuple(supports), thickness=10.0)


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


def mid_width(poly, m) -> float:
    """The region's width square to member m through its mid-span: the piece of the normal line there holding the
    mid-point (or the nearest piece), looked for within 2 widths either side."""
    a, b = np.array(m.a, float), np.array(m.b, float)
    d = (b - a) / np.linalg.norm(b - a)
    n, mid, w = np.array([-d[1], d[0]]), (a + b) / 2, m.width
    cut = shapely.LineString([mid - 2 * w * n, mid + 2 * w * n]).intersection(poly)
    pieces = [g for g in shapely.get_parts(cut) if g.geom_type == "LineString"]
    if not pieces:
        return 0.0
    return min(pieces, key=lambda g: g.distance(shapely.Point(mid))).length


def narrow_left(poly, allowed, gap) -> float:
    """The area of the body's complement (its holes and the outside: the space's edge and an avoid are no walls) a
    disk of `gap` across cannot reach, inside the allowed region: an opening or an open slot under `gap`."""
    minx, miny, maxx, maxy = allowed.union(poly).bounds   # the box's own corners well outside the allowed region
    comp = shapely.box(minx - gap - 1, miny - gap - 1, maxx + gap + 1, maxy + gap + 1).difference(poly)
    g = gap / 2
    return comp.difference(comp.buffer(-g).buffer(g)).intersection(allowed.buffer(-0.05)).area


def check_region(region: Region, lay: Layout, brief: Brief2D, rules: GrowRules):
    """Inside the space and out of every avoid, every keep contained (to TOL), one piece, openings and open slots at
    least min_gap across, every member at least its width at mid-span, every load and support point in the body."""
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
        if rules.hollows == "cost" and hole.distance(forced) >= 0.05:
            assert hole.area >= rules.hollow_cost - 0.05 * hole.length, "a closed opening under hollow_cost left"
    if rules.min_gap - 0.04 > 0:
        assert narrow_left(poly, allowed, rules.min_gap - 0.04) <= 0.02 * poly.length, \
            f"an opening or slot under min_gap {rules.min_gap} across"
    for m in lay.members:
        if math.dist(m.a, m.b) > 1e-6:
            assert mid_width(poly, m) >= m.width - TOL, f"member {m.a}-{m.b} drawn {mid_width(poly, m):.4f} wide"
    loose = poly.buffer(TOL)
    for p in [q for case in brief.cases for q, _ in case] + [q for q, _ in brief.supports]:
        assert loose.contains(shapely.Point(p)), f"the point {p} lies outside the drawn body"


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
                pts = loop_points(GrownLoop((s,)), 0.02)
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
    closed = poly.buffer(radius, quad_segs=32).buffer(-radius, quad_segs=32)
    allowed = allowed_of(brief).buffer(-0.05)
    try:
        return closed.difference(poly).intersection(allowed).area
    except shapely.errors.GEOSException:   # non-noded: a buffer's vertex on poly's edge to 1e-15, snapped to a grid
        grid = 1e-6
        closed, poly, allowed = (shapely.set_precision(shapely.make_valid(g), grid) for g in (closed, poly, allowed))
        return shapely.intersection(shapely.difference(closed, poly, grid_size=grid), allowed, grid_size=grid).area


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
    region = draw(lay, brief, rules, "soft", even=False)   # soft's own drawing (evened: tests/grow/test_forms_even.py)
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
    # smooth's own tapers: the evening would re-size these hand-set widths to the load
    p = region_polygon(draw(lay, brief_of(space), rules_of(), "smooth", even=False))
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
    """An avoid grazing a member: the body clears it, and the member keeps its width by moving off it (a band of its
    full width shifted away from the avoid), not by being cut to under its width."""
    lay, brief = v_case()
    avoid = Polygon(circle(36, 22, 6.5))
    cut = brief_of(brief.space, brief.keep, [circle(36, 22, 6.5)])
    for form in FORMS:
        region = draw(lay, cut, rules_of(), form)
        check_region(region, lay, cut, rules_of())
        assert region_polygon(region).intersection(avoid).area < 0.01
        assert region_polygon(draw(lay, brief, rules_of(), form)).intersection(avoid).area > 1.0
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


# --- review fixes: members at their width on a boundary, openings, smooth's topology ------------------------------


def edge_case():
    """A member laid along the space's bottom edge between two bosses, a strut up to a loaded boss, and a chord
    across a bore (an avoid) straying into it by its sagitta, as the layout lays them."""
    space = [[(0, 0), (120, 0), (120, 60), (0, 60)]]
    keeps = [square(10, 6, 6), square(110, 6, 6), square(60, 50, 6)]
    bore = circle(60, 22, 10, 48)
    a, b = bore[40], bore[44]   # a chord of the bore's lower right
    lay = layout_of(member((10, 0), (110, 0), 8, 2000), member((10, 6), (60, 50), 8, -1500),
                    member((110, 6), (60, 50), 8, -1500), member(a, b, 6, 300), member((110, 6), a, 6, 300),
                    member(b, (60, 50), 6, -300))
    brief = brief_of(space, keeps, [bore], cases=((((60, 50), (0, -3000)),),),
                     supports=(((10, 0), "uv"), ((110, 0), "v")))
    return lay, brief


@pytest.mark.parametrize("form", sorted(FORMS))
def test_a_member_on_a_boundary_keeps_its_width(form):
    """A member on the space's edge, or a chord straying into a bore, drawn at its full width at mid-span (it used to
    be clipped to about half): the strip moves inward, one-sided."""
    lay, brief = edge_case()
    rules = rules_of()
    region = draw(lay, brief, rules, form)
    check_region(region, lay, brief, rules)
    poly = region_polygon(region, 0.02)
    assert mid_width(poly, lay.members[0]) >= 8 - TOL
    assert mid_width(poly, lay.members[3]) >= 6 - TOL


def slot_case():
    """Two parallel members 10mm apart edge to edge, joined at one end only: a slot open to the outside."""
    lay = layout_of(member((10, 20), (90, 20), 6), member((10, 36), (90, 36), 6), member((10, 20), (10, 36), 6))
    return lay, brief_of([[(0, 0), (100, 0), (100, 60), (0, 60)]], [square(10, 28, 9)])


@pytest.mark.parametrize("form", sorted(FORMS))
def test_min_gap_rules_an_open_slot(form):
    """min_gap holds for a slot open to the outside, not only for a closed opening: the 10mm slot is filled under a
    12mm min_gap and left under a 6mm one."""
    lay, brief = slot_case()
    for gap, shut in ((12.0, True), (6.0, False)):
        rules = rules_of(min_gap=gap, inside_r=1.0)
        region = draw(lay, brief, rules, form)
        check_region(region, lay, brief, rules)
        assert region_polygon(region).contains(shapely.Point(60, 28)) == shut


def truss13():
    """A 13-member Pratt-like truss: a bottom chord of four panels, a top chord of two, three posts, four diagonals;
    six triangular openings."""
    bottom = [(0, 0), (40, 0), (80, 0), (120, 0), (160, 0)]
    top = [(40, 40), (80, 40), (120, 40)]
    pairs = list(zip(bottom, bottom[1:])) + list(zip(top, top[1:])) + list(zip(bottom[1:4], top))
    pairs += [((0, 0), (40, 40)), ((40, 0), (80, 40)), ((80, 40), (120, 0)), ((120, 40), (160, 0))]
    lay = layout_of(*(member(a, b, 6) for a, b in pairs))
    brief = brief_of([[(-10, -10), (170, -10), (170, 50), (-10, 50)]], [square(0, 0, 5), square(160, 0, 5)],
                     cases=((((80, 40), (0, -2000)),),), supports=(((0, 0), "uv"), ((160, 0), "v")))
    return lay, brief


def cantilever160():
    """The reviewers' 160 x 80 cantilever: a tip load carried to two wall supports, laid out by the layout."""
    from aicad.kits.grown.kernel.layout import layout
    brief = Brief2D(space=([(0, 0), (160, 0), (160, 80), (0, 80)],), keep=([(150, 30), (160, 30), (160, 50),
                    (150, 50)],), avoid=(), cases=((((160, 40), (0, -5000)),),),
                    supports=(((0, 10), "uv"), ((0, 70), "uv")), thickness=10.0, margin=2.0)
    rules = GrowRules(min_member=4.0, min_gap=4.0, inside_r=1.0, outside_r=1.0, tension=150.0, compression=150.0,
                      modulus=70_000.0)
    return layout(brief, rules, spacing=10.0), brief, rules


@pytest.mark.parametrize("case", ["truss13", "cantilever160"])
def test_smooth_keeps_soft_s_openings(case):
    """Smooth used to close the whole region by max(2 inside_r, min_member, half the widest member), filling a
    truss's openings; it now closes as soft does and blends each joint within a disk, so it has soft's openings."""
    if case == "truss13":
        (lay, brief), rules = truss13(), rules_of(min_member=6.0, min_gap=4.0, inside_r=1.0)
    else:
        lay, brief, rules = cantilever160()
    soft_ = draw(lay, brief, rules, "soft")
    smooth_ = draw(lay, brief, rules, "smooth")
    assert len(soft_.holes) >= (6 if case == "truss13" else 2)
    assert len(smooth_.holes) == len(soft_.holes)
    check_region(smooth_, lay, brief, rules)
    check_region(soft_, lay, brief, rules)
    # smooth's own drawing blends the joints wider than soft's (evened, both are sized by the evening instead)
    assert region_polygon(draw(lay, brief, rules, "smooth", even=False)).area > \
        region_polygon(draw(lay, brief, rules, "soft", even=False)).area


def test_hollows_cost_fills_the_small_openings():
    """hollows="cost" (the form's interim rule): a closed opening whose area is under hollow_cost (mm^2) is filled,
    a larger one left. The truss's end panels are a third smaller than its middle ones."""
    bottom = [(0, 0), (30, 0), (80, 0), (130, 0), (160, 0)]
    top = [(30, 40), (80, 40), (130, 40)]
    pairs = list(zip(bottom, bottom[1:])) + list(zip(top, top[1:])) + list(zip(bottom[1:4], top))
    pairs += [((0, 0), (30, 40)), ((30, 0), (80, 40)), ((80, 40), (130, 0)), ((130, 40), (160, 0))]
    lay = layout_of(*(member(a, b, 6) for a, b in pairs))
    brief = brief_of([[(-10, -10), (170, -10), (170, 50), (-10, 50)]], [square(0, 0, 5), square(160, 0, 5)])
    free = draw(lay, brief, rules_of(min_member=6.0, min_gap=4.0, inside_r=1.0), "soft")
    areas = sorted(Polygon(loop_points(h, 0.05)).area for h in free.holes)
    assert len(areas) == 6 and areas[1] < 0.8 * areas[2]
    cut = (areas[1] + areas[2]) / 2
    rules = rules_of(min_member=6.0, min_gap=4.0, inside_r=1.0, hollows="cost", hollow_cost=cut)
    costed = draw(lay, brief, rules, "soft")
    check_region(costed, lay, brief, rules)
    kept = sorted(Polygon(loop_points(h, 0.05)).area for h in costed.holes)
    assert kept == pytest.approx(areas[2:], rel=1e-4)


def test_smooth_keeps_a_small_opening_its_tapers_would_close():
    """A one-panel truss with fat members: the tapers (1.5x a member's width at its joints) closed the small
    triangle soft keeps (found by the fuzz); smooth then draws plain strips there and keeps both openings."""
    lay = layout_of(member((0.0, 0.0), (22.0, 0.0), 4.75), member((0.0, 37.0), (22.0, 37.0), 4.75),
                    member((0.0, 0.0), (0.0, 37.0), 4.75), member((22.0, 0.0), (22.0, 37.0), 7.71875),
                    member((22.0, 0.0), (0.0, 37.0), 8.3125))
    keeps = [[(5.7, 5.7), (5.7, 0.0), (0.0, 0.0), (0.0, 5.7)], [(16.3, 5.7), (22.0, 5.7), (22.0, 0.0), (16.3, 0.0)]]
    brief = brief_of([[(0, 0), (22.0, 0), (22.0, 37.0), (0, 37.0)]], keeps,
                     cases=((((0.0, 37.0), (0.0, -1000.0)),),), supports=(((0.0, 0.0), "uv"), ((22.0, 0.0), "v")))
    rules = rules_of(min_member=4.75, min_gap=2.0, inside_r=0.0, outside_r=0.0)
    region = draw(lay, brief, rules, "smooth")
    assert len(region.holes) == len(draw(lay, brief, rules, "soft").holes) == 2
    check_region(region, lay, brief, rules)


def test_a_free_crumb_between_forced_runs_is_fitted_with_them():
    """Where a joint blend meets the bore, its booleans left two vertices a fraction of a micrometre past `_ON`: a
    0.04mm free run, splined, met the bore arc at a kink the cap's 1deg draft over 20mm turned back (the smooth cap's
    side[11]). A free run under `SHORT` between forced edges is forced; a longer one stays free."""
    from aicad.kits.grown.kernel.form import SHORT, _noise_forced

    edge = np.array([True, True, False, False, True, True, False, False, False, True])
    lengths = np.array([1.0, 1.0, 0.02, 0.02, 1.0, 1.0, 0.5, 0.5, 0.5, 1.0])
    out = _noise_forced(edge, lengths)
    assert out.tolist() == [True, True, True, True, True, True, False, False, False, True]
    wrapped = np.array([False, True, True, False])   # a short free run over the loop's start
    assert _noise_forced(wrapped, np.array([0.01, 1.0, 1.0, 0.01])).all()
    assert not _noise_forced(np.zeros(4, bool), np.full(4, 0.01)).any()   # a free loop stays free
    assert _noise_forced(edge, np.where(edge, 1.0, SHORT)).tolist() == edge.tolist()


def test_a_spline_crumb_is_tidied_away():
    """An open spline under `SHORT` runs on into a spline beside it, else becomes its chord and is joined as a line
    crumb: no 0.04mm side left for a draft to close."""
    from aicad.kits.grown.kernel.form import SHORT, _tidy

    crumb = ("spline", ((10.0, 0.0), (10.01, 0.005), (10.02, 0.004), (10.04, 0.0)), False)
    long_spline = ("spline", ((0.0, 0.0), (5.0, 1.0), (10.0, 0.0)), False)
    segs = [long_spline, crumb, ("line", (10.04, 0.0), (10.04, -10.0)), ("line", (10.04, -10.0), (0.0, -10.0)),
            ("line", (0.0, -10.0), (0.0, 0.0))]
    out = _tidy(segs)
    assert len(out) == 4 and out[0][0] == "spline" and out[0][1][-1] == (10.04, 0.0)
    arc = ("arc", (0.0, 10.0), (10.0, 0.0), (0.0, 0.0), False)
    segs = [arc, ("spline", ((10.0, 0.0), (10.02, -0.001), (10.0, -0.05)), False), ("line", (10.0, -0.05), (10.0, -10.0)),
            ("line", (10.0, -10.0), (0.0, -10.0)), ("line", (0.0, -10.0), (0.0, 10.0))]
    out = _tidy(segs)
    assert all(s[0] != "spline" for s in out) and len(out) == 4
    assert all(math.dist(start(b), end(a)) < 1e-9 for a, b in zip(out, out[1:] + out[:1]))
    assert min(math.dist(start(s), end(s)) for s in out if s[0] == "line") >= SHORT


def test_a_notch_between_stacked_keeps_is_filled_to_min_gap():
    """Two keeps stacked 4.1mm apart on one member (found by the fuzz): smooth's closing left a 0.8mm dip in the
    notch at each side, under min_gap 10 across; GEOS's inward buffer of the complement left specks at the dip's
    offset cusp, the buffer back over them covered the dip, and it stayed. The erosion is now the box's less the
    body grown, so the dip is filled to what a min_gap disk reaches."""
    lay = layout_of(member((19.0, 54.3828125), (19.0, 71.3001141023657), 5.342824542181228))
    lo, hi = 12.588610549382526, 25.411389450617474
    keeps = [[(lo, 47.97142304938252), (hi, 47.97142304938252), (hi, 60.79420195061748), (lo, 60.79420195061748)],
             [(lo, 64.88872465174822), (hi, 64.88872465174822), (hi, 77.71150355298317), (lo, 77.71150355298317)]]
    brief = brief_of([[(0, 0), (90.0, 0), (90.0, 90.0), (0, 90.0)]], keeps)
    rules = rules_of(min_member=5.342824542181228, min_gap=10.0, inside_r=0.0, outside_r=0.0,
                     directions=(0.0, 45.0, 90.0, 135.0))
    for form in FORMS:
        check_region(draw(lay, brief, rules, form), lay, brief, rules)


def test_a_curve_drawn_as_short_lines_is_not_tidied_into_a_chord():
    """A curve the fit drew as 0.03mm lines round a keep's corner (the fuzz's truss): joined one by one as crumbs,
    each neighbour turned a little off the outline and together they cut the corner by 0.013mm, past TOL. A run of
    short segments as long as SHORT is kept."""
    from aicad.kits.grown.kernel.form import _tidy

    a = np.radians(np.linspace(0, 90, 41))
    arc = 0.3 * np.column_stack([np.cos(a), np.sin(a)])   # 0.012mm chords, 0.47mm in all
    segs = [("line", tuple(p), tuple(q)) for p, q in zip(arc[:-1], arc[1:])]
    segs += [("line", (0.0, 0.3), (-5.0, 0.3)), ("line", (-5.0, 0.3), (-5.0, -5.0)), ("line", (-5.0, -5.0), (0.3, -5.0)),
             ("line", (0.3, -5.0), (0.3, 0.0))]
    out = _tidy(segs)
    drawn = Polygon(np.vstack([loop_points(GrownLoop(tuple(out)), 0.005)]))
    assert shapely.distance(shapely.points(arc), drawn.exterior).max() < TOL


def test_boxy_keeps_a_wide_member_s_width_between_narrow_ones():
    """Members 6, 12 and 6 wide in line (found by the fuzz): the closing left two crumbs in line at the wide one's
    outside corners, GEOS's opening took them for a bevel and tilted its side 0.013mm in, under its width."""
    lay = layout_of(member((21.0, 21.0), (36.0, 21.0), 6.0), member((36.0, 21.0), (51.0, 21.0), 12.0),
                    member((51.0, 21.0), (66.0, 21.0), 6.0))
    brief = brief_of([[(0, 0), (90.0, 0), (90.0, 60.0), (0, 60.0)]], [square(21.0, 21.0, 7.2), square(66.0, 21.0, 7.2)])
    rules = rules_of(min_member=6.0, min_gap=2.0, inside_r=2.5, outside_r=2.5, directions=(0.0, 45.0, 90.0, 135.0))
    for form in FORMS:
        check_region(draw(lay, brief, rules, form), lay, brief, rules)


def test_boxy_draws_an_arc_to_a_keep_s_corner_through_a_booleans_stub():
    """The min_gap fill's arc meets a keep's corner with a 2um stub before it (found by the fuzz): the three points'
    exact circle failed, so the arc's last chord was drawn as a 0.12mm line 98deg off the members' directions."""
    lay = layout_of(member((11.0, 11.0), (26.0, 11.0), 3.0), member((26.0, 11.0), (41.0, 11.0), 3.0),
                    member((41.0, 11.0), (30.393398282201787, 21.606601717798213), 3.0))
    keeps = [square(11.0, 11.0, 3.6), [(26.793398282201785, 18.006601717798212), (33.99339828220179, 18.006601717798212),
                                       (33.99339828220179, 25.206601717798215), (26.793398282201785, 25.206601717798215)]]
    brief = brief_of([[(0, 0), (90.0, 0), (90.0, 60.0), (0, 60.0)]], keeps)
    rules = rules_of(min_member=3.0, min_gap=9.5, inside_r=0.0, outside_r=0.0, directions=(0.0, 45.0, 90.0, 135.0))
    region = draw(lay, brief, rules, "boxy")
    check_region(region, lay, brief, rules)
    assert straight_off_directions(region, brief, rules.directions) == []


def test_boxy_draws_two_arcs_meeting_through_a_booleans_stub():
    """The min_gap fill's arc meets the closing's arc with a 15um stub between them (found by the fuzz): the line
    run took the stub and the second arc's first chord, a 0.1003mm line 10deg off the members' directions. The line
    stops at the stub when the arc from there runs past it, and the stub is tidied as a crumb."""
    lay = layout_of(member((11.0, 42.0), (26.0, 42.0), 3.0), member((26.0, 42.0), (41.0, 42.0), 4.5),
                    member((41.0, 42.0), (25.443650813895957, 26.443650813895957), 3.0))
    lo, hi = 21.843650813895955, 29.043650813895958
    keeps = [square(11.0, 42.0, 3.6), [(lo, 22.843650813895955), (hi, 22.843650813895955), (hi, 30.043650813895958),
                                       (lo, 30.043650813895958)]]
    brief = brief_of([[(0, 0), (90.0, 0), (90.0, 60.0), (0, 60.0)]], keeps)
    rules = rules_of(min_member=3.0, min_gap=9.5, inside_r=2.5, outside_r=0.0, directions=(0.0, 45.0, 90.0, 135.0))
    region = draw(lay, brief, rules, "boxy")
    check_region(region, lay, brief, rules)
    assert straight_off_directions(region, brief, rules.directions) == []


def test_boxy_keeps_a_member_s_width_beside_a_keep_s_step():
    """A 10mm member on a 9.6mm keep (found by the fuzz): the closing's fillet over the 0.2mm step ends 8um off the
    member's side, GEOS's erosion dropped that vertex and tilted the whole side 0.008mm in at mid-span."""
    lay = layout_of(member((14.0, 14.0), (29.0, 14.0), 10.0), member((29.0, 14.0), (44.0, 14.0), 8.0),
                    member((44.0, 14.0), (59.0, 14.0), 4.0), member((59.0, 14.0), (74.0, 14.0), 4.0))
    brief = brief_of([[(0, 0), (90.0, 0), (90.0, 60.0), (0, 60.0)]], [square(14.0, 14.0, 4.8), square(74.0, 14.0, 4.8)])
    rules = rules_of(min_member=4.0, min_gap=2.0, inside_r=1.0, outside_r=2.5, directions=(0.0, 45.0, 90.0, 135.0))
    for form in FORMS:
        check_region(draw(lay, brief, rules, form), lay, brief, rules)


def test_a_short_arc_between_two_fillets_is_refitted_tangent():
    """The main cap's soft underside (the engine's grown cap): two fillets' arcs (r 6.6) with a 0.38mm rounding (r
    1.5) between them, as the fit drew them, 0.8 and 0.3deg off tangent at its ends; a cast part's inside-corner lint
    reads a turn over 1deg as a sharp corner. `_tangent` turns the short arc to touch both, the outline moving under
    TOL / 2."""
    from shapely.geometry import LineString, Point

    segs = [("line", (-23.384226452601617, -39.864728572439624), (-4.4508516355883625, -31.22845234011779)),
            ("arc", (-4.4508516355883625, -31.22845234011779), (-1.2944063826306065, -30.64067936010701),
             (-1.7000188454182819, -37.23169060852718), False),
            ("arc", (-1.2944063826306065, -30.64067936010701), (-0.9195957963086466, -30.611406685217347),
             (-1.2229462788630787, -29.142413894180216), True),
            ("arc", (-0.9195957963086466, -30.611406685217347), (1.1725287242617468, -30.53099484296881),
             (0.37648728055977, -37.079286727297834), False),
            ("line", (1.1725287242617468, -30.53099484296881), (-23.384226452601617, -39.864728572439624))]
    before = LineString(np.vstack([form.segment_points(s, 0.01) for s in segs[:4]]))
    out = form._tangent(segs)
    for a, b in ((out[1], out[2]), (out[2], out[3])):
        assert a[2] == b[1]
        assert form._turn(form._heading(a, True), form._heading(b, False)) < 1e-6
    assert math.isclose(math.dist(out[2][1], out[2][3]), math.dist(segs[2][1], segs[2][3]), rel_tol=1e-9)
    assert max(before.distance(Point(q)) for s in out[1:4] for q in form.segment_points(s, 0.01)) < form.TOL / 2
