"""A shaft's loads read from the model, its strength (DIN 743) and stiffness (loads from the model, plan rev 2 item
6, the reducer's findings 3, 4 and 13): `Train(frame=)` placing members through a frame, `Shaft.of` against the
typed `Shaft`, the refusals, a simply supported shaft against the hand formulas (the reactions, PL^3/48EI, the
slope PL^2/16EI, the twist TL/GJ), DIN 743's factors at their reference points, and the checks."""
import math

import pytest

from aicad import N, deg, m, mm, rpm  # noqa: F401 (N*m)
from aicad.errors import AicadError
from aicad.kits import mech
from aicad.kits.mech.shaft_model import world_frame
from aicad.kits.mech.shaft_strength import (SHAFT_STEELS, ShaftBeam, circumferential_betas, k1, k2, keyseat_betas,
                                            mean_stresses, notch_safety, roughness)
from aicad.kits.mech import ball_bearing
from tests.mech.shaft_rig import MESH, G, P, rig

SPUR_P, SPUR_G = mech.GearSpec(20, 2 * mm), mech.GearSpec(40, 2 * mm)
STEEL = SHAFT_STEELS["42CrMo4"]


# --- Train(frame=) -------------------------------------------------------------------------------------------------

def test_a_framed_train_places_its_members_through_the_frame():
    r = rig(normal="+y", at=(5.0, 7.0, 50.0), link_at=90.0)
    # Datum.frame(normal="+y"): u = z x y = -x, v = +z (the face-frame rule); the wheel at 90deg: along v
    o, x, y, z = world_frame(r, r.wheel, "test", None)
    a = MESH.centre_distance.value
    assert o == pytest.approx((5.0, 7.0, 50.0 + a))
    assert z == pytest.approx((0.0, 1.0, 0.0))
    o, x, y, z = world_frame(r, r.pinion, "test", None)
    assert o == pytest.approx((5.0, 7.0, 50.0)) and x == pytest.approx((-1.0, 0.0, 0.0))  # turn 0: x on the u
    o, _, _, _ = world_frame(r, r.shaft_p, "test", None)
    assert o == pytest.approx((5.0, 7.0 - 10.0, 50.0))  # same_shaft n -10mm: along the frame's n (+y)


def test_a_framed_train_turns_members_about_the_frame_normal():
    r = rig(normal="+x", input_turn=30.0)
    _, x, _, z = world_frame(r, r.pinion, "test", None)
    # normal +x: up is +z, u = z x x = +y, v = x x y = +z; the pinion turned 30deg about +x from u
    assert z == pytest.approx((1.0, 0.0, 0.0))
    assert x == pytest.approx((0.0, math.cos(math.radians(30)), math.sin(math.radians(30))))


def test_put_without_a_frame_is_at_pose():
    from aicad import Assembly

    class A(Assembly):
        def build(self):
            self.p = mech.SpurGear(SPUR_P, 5 * mm)
            self.g = mech.SpurGear(SPUR_G, 5 * mm)
            t = mech.Train([(mech.Mesh(SPUR_P, SPUR_G), self.p, self.g)])
            t.place(t.poses(0 * deg))

    a = A()
    a.record()
    o, _, _, _ = world_frame(a, a.g, "test", None)
    assert o == pytest.approx((mech.Mesh(SPUR_P, SPUR_G).centre_distance.value, 0.0, 0.0))


def test_a_train_frame_must_be_a_datum_frame():
    with pytest.raises(AicadError, match="Datum.frame"):
        mech.Train([(MESH, mech.SpurGear(P, 5 * mm), mech.SpurGear(G, 5 * mm))], frame=(0, 0, 1))


# --- Shaft.of against the typed form --------------------------------------------------------------------------------

def _typed(r, z_gear, toward, bearings, turning, role="a", **kw):
    rating = kw.pop("rating")
    return mech.ShaftLoads(gears=[(rating, role, z_gear * mm, toward * deg)], bearings=[(z * mm, ball_bearing("6204"))
                                                                                  for z in bearings],
                      speed=500 * rpm, turning=turning, **kw)


def test_shaft_of_reads_what_the_typed_form_takes():
    r = rig(normal="+y", link_at=60.0, input_turn=17.0)
    rating = mech.Rating(MESH, torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    read = mech.ShaftLoads.of(r, r.shaft_p, train=r.train(), ratings=[rating], bearings=[r.bearing_p0, r.bearing_p1])
    # the pinion's face from z 10 (same_shaft) for 20mm: its middle at 20; the bearings' centres 7mm past their n;
    # toward the wheel: the link's 60deg less the shaft's own turn (17deg, the input's)
    [g] = read.gears
    assert g.z == pytest.approx(20.0) and math.degrees(g.toward) == pytest.approx(60 - 17)
    assert [z for z, _ in read.bearings] == pytest.approx([-23.0, 57.0])
    assert read.turning == "ccw" and read.speed.value == pytest.approx(500)
    typed = _typed(r, 20.0, 43.0, (-23.0, 57.0), "ccw", rating=rating)
    for (a, b), (c, d) in zip(read.reactions, typed.reactions):
        assert a.value == pytest.approx(c.value) and b.value == pytest.approx(d.value)
    assert read.steps == ((-40.0, 0.0, 20.0), (0.0, 60.0, 25.0))
    assert read.coupling == pytest.approx(-20.0)  # the longer end past a bearing: its step's middle


def test_the_wheel_shaft_turns_the_other_way():
    r = rig(normal="+z")
    rating = mech.Rating(MESH, torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    read = mech.ShaftLoads.of(r, r.shaft_g, train=r.train(), ratings=[rating], bearings=[r.bearing_g0, r.bearing_g1])
    [g] = read.gears
    assert g.role == "b" and read.turning == "cw"
    assert read.speed.value == pytest.approx(500 * 19 / 41)
    flipped = mech.ShaftLoads.of(r, r.shaft_g, train=r.train(), ratings=[rating], bearings=[r.bearing_g0, r.bearing_g1],
                            input="cw")
    assert flipped.turning == "ccw" and flipped.net_thrust.value == pytest.approx(-read.net_thrust.value)


def test_shaft_of_reads_the_keys_on_it():
    r = rig(keys=True)
    rating = mech.Rating(MESH, torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    read = mech.ShaftLoads.of(r, r.shaft_p, train=r.train(), ratings=[rating], bearings=[r.bearing_p0, r.bearing_p1])
    seats = sorted(n[1:] for n in read.notches if n[0] == "keyseat")
    assert seats == [pytest.approx((22.0, 38.0)), pytest.approx((45.0, 55.0))]
    kinds = {r.kind for r in read.notch_results()}
    assert {"shoulder", "keyseat", "plain"} <= kinds


def test_a_bearing_off_the_axis_is_refused_naming_how_far():
    r = rig(off=0.5)
    rating = mech.Rating(MESH, torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    with pytest.raises(AicadError, match=r"bearing_p0 sits 0.5mm off shaft_p's axis"):
        mech.ShaftLoads.of(r, r.shaft_p, train=r.train(), ratings=[rating], bearings=[r.bearing_p0, r.bearing_p1])


def test_shaft_of_refusals():
    r = rig()
    rating = mech.Rating(MESH, torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    other = mech.Rating(mech.Mesh(SPUR_P, SPUR_G), torque=1 * N * m, speed=500 * rpm, width=5 * mm)
    with pytest.raises(AicadError, match="no Rating"):
        mech.ShaftLoads.of(r, r.shaft_p, train=r.train(), ratings=[other], bearings=[r.bearing_p0, r.bearing_p1])
    with pytest.raises(AicadError, match="not a member"):
        mech.ShaftLoads.of(r, r.bearing_p0, train=r.train(), ratings=[rating], bearings=[r.bearing_p0, r.bearing_p1])
    with pytest.raises(AicadError, match="two bearings"):
        mech.ShaftLoads.of(r, r.shaft_p, train=r.train(), ratings=[rating], bearings=[r.bearing_p0])


# --- a simply supported shaft against the hand formulas ---------------------------------------------------------------

def _simple(torque=20.0, d=30.0, span=200.0, overhang=60.0, **kw):
    """A spur pinion at mid-span of a Ø`d` shaft on bearings at 0 and `span`, its coupling `overhang` past the far
    bearing."""
    rating = mech.Rating(mech.Mesh(SPUR_P, SPUR_G), torque=torque * N * m, speed=500 * rpm, width=20 * mm)
    shaft = mech.ShaftLoads(gears=[(rating, "a", span / 2 * mm, 0 * deg)], speed=500 * rpm,
                       bearings=[(0 * mm, ball_bearing("6206")), (span * mm, ball_bearing("6206"))],
                       steps=[(-20 * mm, (span + overhang + 20) * mm, d * mm)], coupling=(span + overhang) * mm, **kw)
    return rating, shaft


def test_a_simply_supported_shaft_matches_the_hand_formulas():
    rating, shaft = _simple()
    p = math.hypot(rating.ft.value, rating.fr.value)  # a spur gear: Ft and Fr, no thrust
    # reactions: half the load each
    (ra, _), (rb, _) = shaft.reactions
    assert ra.value == pytest.approx(p / 2) and rb.value == pytest.approx(p / 2)
    e, d, span = STEEL.youngs, 30.0, 200.0
    i = math.pi * d ** 4 / 64
    got = shaft.stiffness()
    [(_, z, w, slope_gear)] = got["gears"]
    assert z == 100 and w == pytest.approx(p * span ** 3 / (48 * e * i))  # PL^3 / 48EI
    assert slope_gear == pytest.approx(0, abs=1e-12)
    for _, slope in got["bearings"]:
        assert slope == pytest.approx(p * span ** 2 / (16 * e * i))  # PL^2 / 16EI
    # the twist between the gear (z 100) and the coupling (z 260): T L / GJ, T = Ft r = the rating's torque
    angle, length, _, _ = got["twist"]
    j = math.pi * d ** 4 / 32
    assert length == 160 and angle == pytest.approx(20000 * 160 / (STEEL.shear * j))


def test_an_off_centre_load_matches_the_hand_formula():
    # a spur pinion at a = 60 on a 200mm span (b = 140): the reactions P b/L and P a/L, the deflection under the load
    # P a^2 b^2 / (3 E I L)
    rating = mech.Rating(mech.Mesh(SPUR_P, SPUR_G), torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    shaft = mech.ShaftLoads(gears=[(rating, "a", 60 * mm, 0 * deg)], speed=500 * rpm,
                       bearings=[(0 * mm, ball_bearing("6206")), (200 * mm, ball_bearing("6206"))],
                       steps=[(-20 * mm, 280 * mm, 30 * mm)], coupling=260 * mm)
    p = math.hypot(rating.ft.value, rating.fr.value)
    (ra, _), (rb, _) = shaft.reactions
    assert ra.value == pytest.approx(p * 140 / 200) and rb.value == pytest.approx(p * 60 / 200)
    ei = STEEL.youngs * math.pi * 30 ** 4 / 64
    [(_, _, w, _)] = shaft.stiffness()["gears"]
    assert w == pytest.approx(p * 60 ** 2 * 140 ** 2 / (3 * ei * 200))


def test_a_helical_gears_thrust_shifts_the_reactions_by_its_moment():
    # a helical pinion at mid-span: its thrust Fa at the pitch radius r is a couple Fa r in the radial plane, so the
    # reactions are hypot(Fr/2 -+ Fa r / L, Ft/2), and the moment along the shaft jumps by Fa r at the gear
    rating = mech.Rating(MESH, torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    shaft = mech.ShaftLoads(gears=[(rating, "a", 100 * mm, 0 * deg)], speed=500 * rpm,
                       bearings=[(0 * mm, ball_bearing("6206")), (200 * mm, ball_bearing("6206"))],
                       steps=[(-20 * mm, 280 * mm, 30 * mm)], coupling=260 * mm)
    ft, fr, fa = rating.ft.value, rating.fr.value, rating.fa.value
    c = fa * P.pitch_d.value / 2 / 200
    hand = sorted([math.hypot(fr / 2 - c, ft / 2), math.hypot(fr / 2 + c, ft / 2)])
    assert sorted(r.value for r, _ in shaft.reactions) == pytest.approx(hand)
    assert abs(shaft.net_thrust.value) == pytest.approx(fa)
    beam = shaft.beam()
    left, right = beam.at(100, left=True), beam.at(100)
    jump = math.hypot(right[0] - left[0], right[1] - left[1])
    assert jump == pytest.approx(fa * P.pitch_d.value / 2)


def test_a_typed_shoulder_fillet_is_used_and_one_at_no_step_refused():
    rating = mech.Rating(mech.Mesh(SPUR_P, SPUR_G), torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    kw = dict(gears=[(rating, "a", 100 * mm, 0 * deg)], speed=500 * rpm,
              bearings=[(0 * mm, ball_bearing("6206")), (200 * mm, ball_bearing("6206"))],
              steps=[(-20 * mm, 50 * mm, 25 * mm), (50 * mm, 280 * mm, 30 * mm)], coupling=260 * mm)
    sharp = {r.z: r for r in mech.ShaftLoads(**kw).notch_results() if r.kind == "shoulder"}
    round_ = {r.z: r for r in mech.ShaftLoads(**kw, notches=[("shoulder", 50 * mm, 2 * mm)]).notch_results()
              if r.kind == "shoulder"}
    assert "r 0.4" in sharp[50].label and "r 2" in round_[50].label
    assert round_[50].betas[1] < sharp[50].betas[1] and round_[50].fatigue > sharp[50].fatigue
    with pytest.raises(AicadError, match=r"at no step of its diameters \(its shoulders: 50mm\)"):
        mech.ShaftLoads(**kw, notches=[("shoulder", 60 * mm, 1 * mm)])


def test_shaft_of_reads_a_keyseat_cut_with_no_key():
    r = rig(cut=True)
    rating = mech.Rating(MESH, torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    read = mech.ShaftLoads.of(r, r.shaft_p, train=r.train(), ratings=[rating], bearings=[r.bearing_p0, r.bearing_p1])
    assert [n[1:] for n in read.notches] == [pytest.approx((40.0, 56.0))]
    assert "keyseats z 40..56" in read.read


def test_a_gear_flipped_on_its_shaft_reads_the_same():
    rating = mech.Rating(MESH, torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    plain, flipped = rig(link_at=30.0), rig(link_at=30.0, flip_pinion=True)
    a, b = (mech.ShaftLoads.of(x, x.shaft_p, train=x.train(), ratings=[rating], bearings=[x.bearing_p0, x.bearing_p1])
            for x in (plain, flipped))
    assert world_frame(flipped, flipped.pinion, "t", None)[3] == pytest.approx((0.0, -1.0, 0.0))
    assert b.gears[0].z == pytest.approx(a.gears[0].z) and b.turning == a.turning
    assert [x.value for x, _ in b.reactions] == pytest.approx([x.value for x, _ in a.reactions])


def test_a_stepped_shaft_bends_more_where_it_is_thinner():
    _, plain = _simple()
    rating = mech.Rating(mech.Mesh(SPUR_P, SPUR_G), torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    stepped = mech.ShaftLoads(gears=[(rating, "a", 100 * mm, 0 * deg)], speed=500 * rpm,
                         bearings=[(0 * mm, ball_bearing("6206")), (200 * mm, ball_bearing("6206"))],
                         steps=[(-20 * mm, 50 * mm, 25 * mm), (50 * mm, 280 * mm, 30 * mm)], coupling=260 * mm)
    # the thin end's curvature is (30/25)^4 = 2.07 times the plain shaft's: more deflection, the near slope larger
    w_plain, w_step = plain.stiffness()["gears"][0][2], stepped.stiffness()["gears"][0][2]
    assert w_step > w_plain
    (_, s0), (_, s1) = stepped.stiffness()["bearings"]
    assert s0 > s1


def test_the_checks_name_the_worst_notch():
    _, shaft = _simple(span=120, notches=[("keyseat", 160 * mm, 200 * mm), ("groove", 30 * mm, 1 * mm, 0.2 * mm)])
    checks = {c.name: c for c in shaft.checks()}
    fatigue = checks["shaft: fatigue (DIN 743)"]
    assert fatigue.ok and "groove at z 30mm" in fatigue.measured  # bending at the groove; the keyseat sees torque only
    assert checks["shaft: static strength (DIN 743)"].ok
    assert checks["shaft: slope at the bearings"].ok and checks["shaft: deflection at the gears"].ok
    assert "twist" in " ".join(checks)


def test_a_thin_shaft_fails_visibly():
    _, shaft = _simple(torque=300, d=14)
    failed = [c.name for c in shaft.checks() if not c.ok]
    assert "shaft: fatigue (DIN 743)" in failed and "shaft: deflection at the gears" in failed


def test_the_twist_is_information_unless_asked():
    _, shaft = _simple(d=14)
    [twist] = [c for c in shaft.checks() if c.name.endswith("twist")]
    assert twist.ok and twist.note.startswith("info")
    _, asked = _simple(d=14, twist_per_m=0.25 * deg)
    [twist] = [c for c in asked.checks() if c.name.endswith("twist")]
    assert not twist.ok


def test_the_typed_shaft_without_steps_keeps_its_bearing_checks_only():
    rating = mech.Rating(MESH, torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    shaft = mech.ShaftLoads(gears=[(rating, "a", 30 * mm, 0 * deg)], speed=500 * rpm,
                       bearings=[(0 * mm, ball_bearing("6204")), (100 * mm, ball_bearing("6204"))])
    assert len(list(shaft.checks())) == 4
    with pytest.raises(AicadError, match="steps"):
        shaft.beam()


@pytest.mark.parametrize("bad", [dict(steps=[(0 * mm, 0 * mm, 20 * mm)]), dict(notches=[("hole", 1 * mm)]),
                                 dict(material="cheese"),
                                 dict(steps=[(0 * mm, 20 * mm, 20 * mm), (15 * mm, 30 * mm, 25 * mm)]),
                                 dict(steps=[(0 * mm, 10 * mm, 20 * mm), (20 * mm, 30 * mm, 20 * mm)])])
def test_bad_strength_inputs_are_refused(bad):
    rating = mech.Rating(MESH, torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    with pytest.raises(AicadError):
        mech.ShaftLoads(gears=[(rating, "a", 30 * mm, 0 * deg)], speed=500 * rpm,
                   bearings=[(0 * mm, ball_bearing("6204")), (100 * mm, ball_bearing("6204"))], **bad)


# --- DIN 743's factors ----------------------------------------------------------------------------------------------

def test_the_size_and_surface_factors_at_their_reference_points():
    assert k2(7.5) == 1 and k2(150) == 0.8 and k2(7.5 * 20 ** 0.5) == pytest.approx(0.9)
    assert k1(16) == (1.0, 1.0)
    km, ke = k1(160)  # lg 10 = 1
    assert km == pytest.approx(0.74) and ke == pytest.approx(0.66)
    assert roughness(1.0, 1000) == (1.0, 1.0)  # lg 1 = 0: a polished surface
    kf, kt = roughness(10.0, 2000)  # lg 10 = 1, lg 100 = 2: K_F = 1 - 0.22
    assert kf == pytest.approx(0.78) and kt == pytest.approx(0.575 * 0.78 + 0.425)


def test_the_keyseat_factor_at_its_reference_size():
    bs, bb, bt = keyseat_betas(40, 1000)  # 3.0 (1000/1000)^0.38 at d_BK 40mm
    assert bb == pytest.approx(3.0) and bt == pytest.approx(0.56 * 3 + 0.1)


def test_a_shoulders_factor_is_near_petersons():
    # D/d 1.2, r/d 0.05 in bending: Peterson's chart reads about 1.95 (alpha); the formula's 1.98, beta under it
    t = 2.0
    r, d = 1.0, 20.0
    alpha = 1 + 1 / math.sqrt(0.62 * r / t + 11.6 * r / d * (1 + 2 * r / d) ** 2 + 0.2 * (r / t) ** 3 * d / 24)
    assert alpha == pytest.approx(1.984, abs=0.002)
    _, beta, _ = circumferential_betas("shoulder", 20, 24, 1.0, 900)
    assert 1 < beta < alpha


def test_a_smooth_notch_in_bending_is_the_material_limit():
    # betas 1, Rz 1um (K_F 1), d 7.5mm (K2 1), d_eff 16 (K1 1): K = 1, sigma_bWK = 0.5 R_m = 550MPa, no mean
    # stress: S = 550 / sigma_ba; static: 1.2 R_e / (peak sigma_b) = 1080 / (2 sigma_b)
    wb = math.pi * 7.5 ** 3 / 32
    got = notch_safety("shoulder", 0, 7.5, "x", (1.0, 1.0, 1.0), STEEL, 16, 1.0, 10000, 0, 0, application=1.0,
                       peak=2.0, reversing=False)
    assert got.fatigue == pytest.approx(550 / (10000 / wb))
    assert got.static == pytest.approx(1.2 * 900 / (2 * 10000 / wb))
    # torque only, steady: no fatigue amplitude; static against 1.2 R_e / sqrt(3)
    wt = 2 * wb
    got = notch_safety("keyseat", 0, 7.5, "x", (1.0, 1.0, 1.0), STEEL, 16, 1.0, 0, 5000, 0, application=1.0,
                       peak=1.0, reversing=False)
    assert math.isinf(got.fatigue) and got.static == pytest.approx(1.2 * 900 / math.sqrt(3) / (5000 / wt))
    # reversed: tau_tWK = 0.3 R_m = 330
    got = notch_safety("keyseat", 0, 7.5, "x", (1.0, 1.0, 1.0), STEEL, 16, 1.0, 0, 5000, 0, application=1.0,
                       peak=1.0, reversing=True)
    assert got.fatigue == pytest.approx(330 / (5000 / wt))


def test_a_high_mean_stress_caps_the_amplitude_at_yield():
    # DIN 743-1 case 2: sigma_ADK = sigma_WK / (1 + psi sigma_mv/sigma_a) until sigma_mv/sigma_a passes
    # (sigma_FK - sigma_WK) / (sigma_WK - psi sigma_FK), then sigma_FK / (1 + sigma_mv/sigma_a). Smooth 7.5mm notch
    # in 42CrMo4: sigma_WK 550, psi 550/1650, sigma_FK = K2F 1.2 x R_e 900 = 1080: the case changes at 2.79
    wb, wt = math.pi * 7.5 ** 3 / 32, math.pi * 7.5 ** 3 / 16
    s_wk, psi, s_fk = 550.0, 550 / 1650, 1080.0
    change = (s_fk - s_wk) / (s_wk - psi * s_fk)
    assert change == pytest.approx(2.789, abs=1e-3)
    bending = 2000.0
    sigma_a = bending / wb
    for ratio in (1.0, change, 10.0):
        torque = ratio * sigma_a / math.sqrt(3) * wt  # sigma_mv = sqrt(3) tau_m
        got = notch_safety("shoulder", 0, 7.5, "x", (1.0, 1.0, 1.0), STEEL, 16, 1.0, bending, torque, 0,
                           application=1.0, peak=1.0, reversing=False)
        adk = min(s_wk / (1 + psi * ratio), s_fk / (1 + ratio))
        assert got.fatigue == pytest.approx(adk / sigma_a)
        if ratio == 10.0:  # past the change the yield line governs: the uncapped limit read it 29% high
            assert got.fatigue == pytest.approx(s_fk / (1 + ratio) / sigma_a)
            assert s_wk / (1 + psi * ratio) / sigma_a > 1.25 * got.fatigue


def test_a_compressive_mean_takes_the_h_rule():
    # DIN 743-1 §4.3: sigma_zdm + sigma_bm < 0: H = s^3/|s| + 3 tau^2, sigma_mv = sign(H) sqrt|H|; under 0 read as 0
    assert mean_stresses(30.0, 40.0) == pytest.approx((math.sqrt(900 + 3 * 1600), math.sqrt(900 + 3 * 1600) / 3 ** .5))
    mv, tmv = mean_stresses(-30.0, 40.0)  # torsion outweighs: H = -900 + 4800
    assert mv == pytest.approx(math.sqrt(3900)) and tmv == pytest.approx(mv / math.sqrt(3))
    assert mean_stresses(-80.0, 20.0) == (0.0, 0.0)  # H = -6400 + 1200 < 0: no credit taken for the compression
    assert mean_stresses(-30.0, 0.0) == (0.0, 0.0)


def test_a_compressive_axial_mean_reads_no_worse_than_none_and_a_tensile_one_worse():
    def at(axial):
        return notch_safety("shoulder", 0, 20, "x", (1.5, 1.8, 1.3), STEEL, 20, 6.3, 50000, 80000, axial,
                            application=1.0, peak=1.0, reversing=False).fatigue
    none, pull, push = at(0.0), at(20000.0), at(-20000.0)
    assert pull < none < push  # the torque's mean is lowered by the compression (H), raised by the tension
    no_mean = notch_safety("shoulder", 0, 20, "x", (1.5, 1.8, 1.3), STEEL, 20, 6.3, 50000, 0, 0, application=1.0,
                           peak=1.0, reversing=False).fatigue
    assert at(-200000.0) == pytest.approx(no_mean)  # compression past the torque: sigma_mv read as 0


def test_the_axial_force_is_read_in_tension_positive():
    # ShaftBeam.at's N sums the -z side's forces: a gear pushing +z at 50, its thrust taken at 100: 50 to 100 is in
    # compression, so the section's force (+ in tension) is -N there; ShaftLoads passes that sign to notch_safety
    beam = ShaftBeam([(0, 100, 20)], [((0, 0, 1000.0), (0, 0, 50)), ((0, 0, -1000.0), (0, 0, 100))], [], (0, 100),
                     210000, 80800)
    assert beam.at(75)[3] == pytest.approx(1000.0) and beam.at(25)[3] == 0
    helical = mech.Rating(mech.Mesh(P, G), torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    shaft = mech.ShaftLoads(gears=[(helical, "a", 100 * mm, 0 * deg)], speed=500 * rpm,
                            bearings=[(0 * mm, ball_bearing("6206")), (200 * mm, ball_bearing("6206"))],
                            steps=[(-20 * mm, 280 * mm, 30 * mm)], coupling=260 * mm,
                            notches=[("groove", 50 * mm, 0.5 * mm, 1 * mm), ("groove", 150 * mm, 0.5 * mm, 1 * mm)])
    thrust_z = shaft.bearings[shaft.thrust_on][0]
    gear_fz = shaft._forces()[0][0][2]
    assert abs(gear_fz) > 1 and thrust_z in (0, 200)
    grooves = {r.z: r.axial for r in shaft.notch_results() if r.kind == "groove"}
    held, free = (50, 150) if thrust_z == 0 else (150, 50)
    # the gear pushes toward the bearing that holds it: compression between them; away from it: tension
    assert (grooves[held] < 0) == ((thrust_z - 100) * gear_fz > 0) and grooves[held] != 0
    assert grooves[free] == 0


def test_the_steels_are_offered():
    assert {"42CrMo4", "34CrNiMo6", "C45"} <= set(mech.SHAFT_STEELS)
    assert isinstance(mech.SHAFT_STEELS["C45"], mech.ShaftSteel)


def test_a_shaft_turned_over_in_its_bearings_reads_its_turn_and_thrust_the_other_way():
    """The sense is about the shaft's own +z: turned over, the same shaft turns the other way about it and its gear's
    thrust points the other way along it, its size unchanged (#200)."""
    rating = mech.Rating(MESH, torque=20 * N * m, speed=500 * rpm, width=20 * mm)
    plain, over = (mech.ShaftLoads.of(x, x.shaft_g, train=x.train(), ratings=[rating],
                                      bearings=[x.bearing_g0, x.bearing_g1])
                   for x in (rig(normal="+z"), rig(normal="+z", flip_wheel_shaft=True)))
    assert (plain.turning, over.turning) == ("cw", "ccw")
    assert over.net_thrust.value == pytest.approx(-plain.net_thrust.value) and plain.net_thrust.value


def test_a_herringbone_gear_puts_no_thrust_on_its_shaft():
    """Its two halves' thrusts balance, and each half alone overlaps (#199)."""
    a, b = (mech.GearSpec(z, 1.5 * mm, helix_angle=30 * deg, hand=hand, herringbone=True)
            for z, hand in ((20, "right"), (40, "left")))
    rating = mech.Rating(mech.Mesh(a, b), torque=10 * N * m, speed=500 * rpm, width=20 * mm)
    assert rating.fa.value == 0
    assert rating.overlap_ratio == pytest.approx(10 * math.sin(math.radians(30)) / (math.pi * 1.5))
    shaft = mech.ShaftLoads(gears=[(rating, "a", 20 * mm, 0 * deg)], speed=500 * rpm, turning="ccw",
                            bearings=[(0 * mm, ball_bearing("6204")), (60 * mm, ball_bearing("6204"))])
    assert shaft.net_thrust.value == 0
