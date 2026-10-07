"""Tooth profiles (G1 Task 3, spec §2.2): a tooth on +u, a ring's space on +u,
12 exact involute points per flank (checked against the tooth thickness, so
the backlash's sign too), tangent fillets, the self-test, and the built
splines within 0.002 x module of the involute."""
import math
import re

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GeomAbs import GeomAbs_BSplineCurve, GeomAbs_Line
from OCP.gp import gp_Pnt, gp_Vec

from aicad import mm
from aicad.errors import AicadError
from aicad.profile import Profile, using
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import centroid, edges_of, is_valid
from aicad.kits import mech
from tests.mech.gears import Gear, Ring

A20 = math.radians(20)


def inv(a):
    return math.tan(a) - a


def seg(sketch, key):
    return next(e for e in sketch.dims["segments"] if e[0] == key)


def arc_length(entry):
    (a, _, b), c, r = entry[2], entry[3], entry[4]
    turn = (math.atan2(b[1] - c[1], b[0] - c[0]) - math.atan2(a[1] - c[1], a[0] - c[0])) % (2 * math.pi)
    return r * (turn if entry[5] else 2 * math.pi - turn)


def test_an_external_gear_has_a_tooth_on_plus_u():
    s = mech.GearSpec(12, 2 * mm)
    tip = seg(mech.gear_sketch(s), "tip_0")
    mid = tip[2][1]
    assert math.atan2(mid[1], mid[0]) == pytest.approx(0.0, abs=1e-12)
    assert math.hypot(*mid) == pytest.approx(s.tip_d.value / 2)


def test_a_ring_has_a_space_on_plus_u():
    s = mech.GearSpec(42, 2 * mm, internal=True)
    root = seg(mech.ring_sketch(s), "root_0")
    mid = root[2][1]
    assert math.atan2(mid[1], mid[0]) == pytest.approx(0.0, abs=1e-12)
    assert math.hypot(*mid) == pytest.approx(s.root_d.value / 2)


@pytest.mark.parametrize("make, side", [("external", -1), ("external", +1), ("internal", -1), ("internal", +1)])
def test_every_flank_is_12_points_on_the_involute_of_its_thickness(make, side):
    """Each point P on the flank of lobe k satisfies: polar(P) + side * inv(acos(rb/|P|)) = 360k/z + side *
    half-angle at the base circle, the half-angle from KHK's tooth (or space) thickness thinned by the backlash."""
    internal = make == "internal"
    z, m, b = (42, 1.5, 0.1) if internal else (15, 1.5, 0.1)
    s = mech.GearSpec(z, m * mm, internal=internal, backlash=b * mm)
    r, rb = z * m / 2, z * m / 2 * math.cos(A20)
    if internal:
        width = math.pi * m / 2 + 2 * s.shift * m * math.tan(A20) + b  # the space widens
    else:
        width = math.pi * m / 2 + 2 * s.shift * m * math.tan(A20) - b  # the tooth thins
    base_half = width / (2 * r) + inv(A20)
    sketch = mech.ring_sketch(s) if internal else mech.gear_sketch(s)
    for k in (0, 7):
        entry = seg(sketch, f"flank_{k}_{'cw' if side < 0 else 'ccw'}")
        assert entry[1] == "spline" and len(entry[2]) == 12
        for p in entry[2]:
            got = math.atan2(p[1], p[0]) + side * inv(math.acos(min(1.0, rb / math.hypot(*p))))
            want = 2 * math.pi * k / z + side * base_half
            assert math.remainder(got - want, 2 * math.pi) == pytest.approx(0.0, abs=1e-9)


def test_backlash_thins_an_external_tooth_and_widens_a_ring_space():
    thin, full = (mech.gear_sketch(mech.GearSpec(20, 2 * mm, backlash=b * mm)) for b in (0.2, 0))
    assert arc_length(seg(thin, "tip_0")) < arc_length(seg(full, "tip_0"))
    wide, tight = (mech.ring_sketch(mech.GearSpec(40, 2 * mm, internal=True, backlash=b * mm, root_fillet=0 * mm))
                   for b in (0.2, 0))
    assert arc_length(seg(wide, "root_0")) > arc_length(seg(tight, "root_0"))  # the space's floor
    assert arc_length(seg(wide, "tip_0")) < arc_length(seg(tight, "tip_0"))  # the ring tooth's tip


def test_the_external_root_fillet_is_tangent_to_the_root_circle_and_the_radial_line():
    s = mech.GearSpec(15, 2 * mm)  # its root circle is inside its base circle
    sketch = mech.gear_sketch(s)
    fillet = seg(sketch, "fillet_0_cw")
    c, rho = fillet[3], fillet[4]
    assert rho == pytest.approx(0.38 * 2)
    assert math.hypot(*c) == pytest.approx(s.root_d.value / 2 + rho)
    q = seg(sketch, "radial_0_cw")[2][1]
    assert abs(c[0] * q[1] - c[1] * q[0]) / math.hypot(*q) == pytest.approx(rho)


def test_the_ring_fillet_is_tangent_to_its_root_circle_and_its_flank():
    s = mech.GearSpec(42, 2 * mm, internal=True)
    sketch = mech.ring_sketch(s)
    c, rho = seg(sketch, "fillet_0_cw")[3], seg(sketch, "fillet_0_cw")[4]
    assert 0 < rho <= 0.38 * 2 + 1e-9  # the stored radius is |start - centre|, so within float noise
    assert math.hypot(*c) == pytest.approx(s.root_d.value / 2 - rho)
    rb, half = s.radii()[1], s.space_half_angle(s.radii()[1])

    def flank(t):  # the space's clockwise flank, written out
        rr, a = rb * math.hypot(1, t), -(half - (t - math.atan(t)))
        return rr * math.cos(a), rr * math.sin(a)

    t_top = math.sqrt((s.radii()[3] / rb) ** 2 - 1)
    nearest = min(math.dist(c, flank(t_top * i / 20000)) for i in range(20001))
    assert nearest == pytest.approx(rho, abs=1e-5)


def test_a_given_root_fillet_too_big_is_bad_gear():
    with pytest.raises(mech.GearError) as exc:
        mech.gear_sketch(mech.GearSpec(15, 2 * mm, root_fillet=3 * mm))
    assert "does not fit" in exc.value.message and exc.value.source.startswith(__file__)


def test_the_wrong_sketch_for_the_gear_is_bad_gear():
    with pytest.raises(mech.GearError) as exc:
        mech.gear_sketch(mech.GearSpec(42, 2 * mm, internal=True))
    assert "ring_sketch" in exc.value.message


# --- added in Task 3: the tip land under the backlash in force, the other refusals, the fillet's fit -----------------


def test_a_tooth_pointed_by_the_backlash_in_force_is_bad_gear_at_the_sketch_line():
    """Construction judges pointedness on geometry alone; the sketch, under the backlash in force. 12 teeth at shift
    0.7 keep 0.11mm of tip at no backlash and none at the default profile's 0.1mm."""
    s = mech.GearSpec(12, 1 * mm, shift=0.7)
    with pytest.raises(mech.GearError) as exc:
        mech.gear_sketch(s)
    assert "pointed" in exc.value.message and "0.1mm backlash in force" in exc.value.message
    assert exc.value.source.startswith(__file__)
    mech.gear_sketch(mech.GearSpec(12, 1 * mm, shift=0.7, backlash=0 * mm))  # draws at no backlash
    _names_the_backlash_that_keeps_a_tip(exc.value.message, s)


def _names_the_backlash_that_keeps_a_tip(message: str, spec):
    """Final fix T3a: the refusal names the most backlash that keeps a tip, b + land·r/r_a (the land is linear in
    the backlash), rounded down: a tip at it, none 0.002mm above; and the label once, not twice."""
    most = float(re.search(r"a backlash of at most ([\d.]+)mm keeps a tip", message).group(1))
    with using(Profile(gear_backlash=most * mm)):
        assert spec.top_land.value > 0
    with using(Profile(gear_backlash=(most + 0.002) * mm)):
        assert spec.top_land.value <= 0
    assert message.count(spec.label) == 1 and "otherwise" in message, message


def test_an_auto_shifted_pinion_pointed_by_the_backlash_names_the_teeth_that_draw():
    """8 teeth at 20deg keep 0.04mm of tip on geometry and none after the default 0.1mm; less shift would undercut,
    so the advice is more teeth (or less backlash), and the count it names draws."""
    with pytest.raises(mech.GearError) as exc:
        mech.gear_sketch(mech.GearSpec(8, 1 * mm))
    message = exc.value.message
    assert "keeps a tip" in message and "less shift," not in message and "process's default" in message
    _names_the_backlash_that_keeps_a_tip(message, mech.GearSpec(8, 1 * mm))
    teeth = int(re.search(r"use (\d+)\+ teeth", message).group(1))
    assert teeth > 8
    mech.gear_sketch(mech.GearSpec(teeth, 1 * mm))


def test_a_ring_tooth_pointed_by_the_projects_backlash_is_bad_gear():
    s = mech.GearSpec(40, 1 * mm, internal=True)
    mech.ring_sketch(s)
    with using(Profile(gear_backlash=1.2 * mm)):  # a 0.017mm tip at 1mm, none at 1.2mm
        with pytest.raises(mech.GearError) as exc:
            mech.ring_sketch(s)
    assert "pointed" in exc.value.message and "[fits] gear_backlash" in exc.value.message
    assert exc.value.source.startswith(__file__)
    _names_the_backlash_that_keeps_a_tip(exc.value.message, s)


def test_a_ring_spec_given_to_gear_sketch_and_back_names_the_other_function():
    with pytest.raises(mech.GearError) as exc:
        mech.ring_sketch(mech.GearSpec(20, 2 * mm))
    assert "gear_sketch" in exc.value.message and exc.value.source.startswith(__file__)
    with pytest.raises(mech.GearError, match="takes a GearSpec"):
        mech.gear_sketch(20)


def test_the_largest_root_fillet_is_named_and_a_defaulted_one_is_cut_to_fit():
    with pytest.raises(mech.GearError) as exc:
        mech.gear_sketch(mech.GearSpec(15, 2 * mm, root_fillet=1.5 * mm))
    most = float(exc.value.message.split("at most ")[1].split("mm")[0])
    mech.gear_sketch(mech.GearSpec(15, 2 * mm, root_fillet=(most - 0.01) * mm))  # just under it draws
    with pytest.raises(mech.GearError, match="does not fit the 30-tooth ring"):
        mech.ring_sketch(mech.GearSpec(30, 1.5 * mm, internal=True, shift=0.3, root_fillet=0.57 * mm))
    cut = seg(mech.ring_sketch(mech.GearSpec(30, 1.5 * mm, internal=True, shift=0.3)), "fillet_0_cw")[4]
    assert 0 < cut < 0.38 * 1.5  # 0.9 of the largest that fits, silently


def test_a_zero_root_fillet_draws_none():
    for sketch in (mech.gear_sketch(mech.GearSpec(15, 2 * mm, root_fillet=0 * mm)),
                   mech.ring_sketch(mech.GearSpec(42, 2 * mm, internal=True, root_fillet=0 * mm))):
        assert not any(k.startswith("fillet") for k in sketch.keys)
    keys = mech.gear_sketch(mech.GearSpec(15, 2 * mm, root_fillet=0 * mm)).keys
    assert keys[:5] == ("root_0", "radial_0_cw", "flank_0_cw", "tip_0", "flank_0_ccw")


def _base_curve(built, tag):
    """The curve a side face sweeps from, at the sketch plane: its lowest edge that is not a line."""
    face = built.faces(tag).one().face
    curves = [BRepAdaptor_Curve(e) for e in edges_of(face)]
    curves = [c for c in curves if c.GetType() != GeomAbs_Line]
    return min(curves, key=lambda c: c.Value(c.FirstParameter()).Z())


def _ends(curve):
    """[(point, unit tangent)] at both ends of `curve`."""
    out = []
    for u in (curve.FirstParameter(), curve.LastParameter()):
        p, d = gp_Pnt(), gp_Vec()
        curve.D1(u, p, d)
        out.append(((p.X(), p.Y()), (d.X() / d.Magnitude(), d.Y() / d.Magnitude())))
    return out


def _corner_deg(built, a, b):
    """The angle (deg) between the built curves of side faces a and b where they meet."""
    for p, s in _ends(_base_curve(built, a)):
        for q, t in _ends(_base_curve(built, b)):
            if math.dist(p, q) < 1e-6:
                return math.degrees(math.asin(min(1.0, abs(s[0] * t[1] - s[1] * t[0]))))
    raise AssertionError(f"{a} and {b} do not meet")


@pytest.mark.parametrize("z, m", [(60, 1), (45, 1.5)])
def test_a_root_outside_the_base_circle_has_its_fillet_tangent_to_the_involute_on_the_built_solid(z, m):
    """No radial lines: each fillet is tangent to the root circle and to the involute itself (the built corners
    were 14.6deg and 12.1deg when the fillet ended radially)."""
    p = Gear(spec=mech.GearSpec(z, m * mm))
    keys = mech.gear_sketch(p.spec).keys
    assert keys[:6] == ("root_0", "fillet_0_cw", "flank_0_cw", "tip_0", "flank_0_ccw", "fillet_0_ccw")
    built = evaluate(p)
    assert is_valid(built.body.shape)
    side = p.teeth.side
    for a, b in (("root_0", "fillet_0_cw"), ("fillet_0_cw", "flank_0_cw"), ("flank_0_ccw", "fillet_0_ccw"),
                 ("fillet_0_ccw", "root_1")):
        assert _corner_deg(built, side[a], side[b]) < 1e-6, (a, b)


def test_the_self_test_catches_a_flank_that_is_not_an_involute(monkeypatch):
    from aicad.kits.mech import tooth

    real = tooth.involute
    monkeypatch.setattr(tooth, "involute", lambda rb, t, c, h, side: real(rb, t, c + 1e-3 * t, h, side))
    with pytest.raises(AicadError) as exc:  # an aicad bug: code "error"
        mech.gear_sketch(mech.GearSpec(15, 2 * mm))
    assert exc.value.code == "error" and "self-test" in exc.value.message


def test_a_gear_builds_one_face_per_flank():
    p = Gear(spec=mech.GearSpec(12, 1.5 * mm))
    built = evaluate(p)
    assert is_valid(built.body.shape)
    for k in range(12):
        for side in ("cw", "ccw"):
            assert built.faces(p.teeth.side[f"flank_{k}_{side}"]).one()


def test_a_rings_space_is_on_plus_x_in_its_parts_frame():
    p = Ring(spec=mech.GearSpec(42, 1.5 * mm, internal=True))
    built = evaluate(p)
    assert is_valid(built.body.shape)
    c = centroid(built.faces(p.teeth.side["root_0"]).one().face)
    assert c[0] > 0 and abs(c[1]) < 1e-6


@pytest.mark.parametrize("z, m, b", [(15, 2, None), (8, 3, 0)])  # 8T m3: the worst measured, 5.3um
def test_the_built_flank_is_the_involute_within_0_002_module(z, m, b):
    s = mech.GearSpec(z, m * mm, backlash=None if b is None else b * mm)
    p = Gear(spec=s)
    face = evaluate(p).faces(p.teeth.side["flank_0_cw"]).one().face
    rb, half = s.radii()[1], s.tooth_half_angle(s.radii()[1])
    worst = 0.0
    for edge in edges_of(face):
        curve = BRepAdaptor_Curve(edge)
        if curve.GetType() != GeomAbs_BSplineCurve:
            continue
        for k in range(101):
            q = curve.Value(curve.FirstParameter() + (curve.LastParameter() - curve.FirstParameter()) * k / 100)
            rr = math.hypot(q.X(), q.Y())
            want = -half + inv(math.acos(min(1.0, rb / rr)))  # the clockwise flank's polar angle at that radius
            worst = max(worst, rr * abs(math.remainder(math.atan2(q.Y(), q.X()) - want, 2 * math.pi)))
    assert worst < 0.002 * m
