"""The helical reducer's build-order addition (`kernel.states._meshed`): two gears in mesh (`aicad.traits` "gear")
slide out of mesh along their common axis, a helical pair turning as it goes, so the build order takes a gear off
its mate axially instead of sweeping its twisted teeth against the mate's, a distance measured on B-spline faces at
every step (this pair's order took 39s that way, 3s along the guide; the reducer's did not finish in 10 minutes).
Off the centre distance, or a herringbone, no guide."""
from aicad import Assembly, build, build_order, deg, mm
from aicad.kits import mech

A = mech.GearSpec(16, 1 * mm, helix_angle=15 * deg, hand="right")
B = mech.GearSpec(24, 1 * mm, helix_angle=15 * deg, hand="left")
PAIR = mech.Mesh(A, B)


class Pair(Assembly):
    a_spec, b_spec, off = A, B, 0.0

    def build(self):
        mesh = mech.Mesh(self.a_spec, self.b_spec)
        self.a = mech.SpurGear(self.a_spec, 6 * mm)
        pose = mesh.pose_b(angle_a=0 * deg)
        self.b = mech.SpurGear(self.b_spec, 6 * mm).at(pose.u + self.off * mm, pose.v, 0 * mm, turn=pose.turn)

    def checks(self):
        yield build_order(self)


def _units(part):
    r = build(part)
    kids = r.built.children
    return kids["a"], kids["b"]


def test_meshed_gears_share_their_axis_as_a_guide():
    from aicad.kernel.states import _meshed

    a, b = _units(Pair())
    axis = _meshed(a, b)
    assert axis is not None and abs(abs(axis[2]) - 1) < 1e-9
    assert _meshed(b, a) is not None


def test_apart_or_herringbone_no_guide():
    from aicad.kernel.states import _meshed

    a, b = _units(type("Apart", (Pair,), {"off": 5.0})())
    assert _meshed(a, b) is None
    ha = mech.GearSpec(16, 1 * mm, helix_angle=30 * deg, herringbone=True)
    hb = mech.GearSpec(24, 1 * mm, helix_angle=30 * deg, hand="left", herringbone=True)
    a, b = _units(type("Herring", (Pair,), {"a_spec": ha, "b_spec": hb})())
    assert _meshed(a, b) is None


def test_the_build_order_takes_a_gear_off_its_mate_axially():
    r = build(Pair(), level="heavy")
    [c] = [c for c in r.checks if c.name.startswith("build_order")]
    assert c.passed, c.message
