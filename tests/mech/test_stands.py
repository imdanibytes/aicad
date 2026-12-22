"""`mech.stands_ok`, round two (loads from the model, spec section B): each link's own weight, loads off the middle split
between the sides, a canvas slung between two rails, the cross rails as beams, tube buckling (EN 1993-1-1 6.3.1) and
a pin's bearing and tear-out in a tube's walls and the tube's shear beside it, and its bearing on a plate tab (EN
1993-1-8 Tables 3.3 and 3.4, the tab's e1 along the pin's force), each against a hand calculation."""
import math

import pytest

from aicad import (
    Assembly,
    Box,
    Cut,
    Cylinder,
    Force,
    Length,
    N,
    Part,
    Tool,
    build,
    deg,
    kg,
    mm,
)
from aicad.kits import mech, weld
from aicad.kits.mech.stands import (
    bearing_resistance,
    buckling,
    chi,
    eye_plate,
    sling_pull,
    tube_shear,
)
from aicad.profile import Profile

G = 9.80665


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


def _by(checks):
    return {c.name.split(": ", 1)[1]: c for c in checks}


def beam(**kw):
    """A two-link frame: a ground block standing on feet at (0, -100) and (400, -100), and a link pinned to it at
    (0, 0) and resting on a stop of the ground's at (400, 0): a simply supported beam 400mm long."""
    g, b = kw.pop("links", (Block(), Block()))
    lk = mech.Linkage(g, [mech.LinkPin("a", g, (0, 0), b, (0, 0), d=8 * mm)], drive="a", range=(0 * deg, 10 * deg),
                      normal="-y", name="beam")
    return lk, g, b, dict(feet=[(g, (0, -100)), (g, (400, -100))], stops=[mech.Stop(g, (400, 0), b, (0, 1))])


def _newtons(text: str) -> float:
    value = text.split()[-1] if " " in text else text
    return float(value[:-2]) * 1000 if value.endswith("kN") else float(value[:-1])


def test_each_links_own_weight_is_held_at_its_centre():
    # the beam 10kg at its middle (200, 0), the ground 5kg at (200, -50), one plane:
    # the stop bears half the beam's weight, 98.07 / 2 = 49.0N; each foot half of both, (98.07 + 49.03) / 2 = 73.5N
    lk, g, b, args = beam()
    got = _by(mech.stands_ok(lk, loads=[mech.Push(b, (200, 0), (0 * N, 0 * N))], sides=1,
                          weight={b: (10 * kg, (200, 0)), g: (5 * kg, (200, -50))}, **args))
    assert got["held"].ok and "its own weight 147N" in got["held"].note
    stop = next(c for n, c in got.items() if n.startswith("stop"))
    assert _newtons(stop.note) == pytest.approx(10 * G / 2, rel=1e-3)
    assert "takes 73.5N" in got["on its feet"].note
    gone = _by(mech.stands_ok(lk, loads=[mech.Push(b, (200, 0), (0 * N, 0 * N))], sides=1, weight=False, **args))
    assert "weight=False" in gone["held"].note


def test_a_link_with_no_tubes_splits_its_weight_evenly_and_says_so():
    lk, g, b, args = beam()
    got = _by(mech.stands_ok(lk, loads=[mech.Push(b, (200, 0), (0 * N, 0 * N))], weight={b: (10 * kg, (200, 0))},
                          **args))
    stop = next(c for n, c in got.items() if n.startswith("stop"))
    assert stop.note == "bears 24.5N a side"  # 98.07N / 2 at the stop, halved between the sides
    assert "split evenly between the sides" in got["held"].note


def test_a_load_off_the_middle_is_split_by_lever():
    # 1000N at the beam's middle, 0.8 of the way to the +normal side: the stop bears half of each side's share,
    # 400N on the + side (-y, the plane's normal) and 100N on the other
    lk, g, b, args = beam()
    got = _by(mech.stands_ok(lk, loads=[mech.Push(b, (200, 0), (0 * N, -1000 * N), side=0.8)], weight=False, **args))
    stop = next(c for n, c in got.items() if n.startswith("stop"))
    assert stop.note == "bears 400N on the -y side, 100N on the +y side"


class Frame(Assembly):
    """A seat frame in its own x and y: side rails 7/8 x .065in at z = +-225 from (0, 0) to (400, 0), cross rails
    3/4 x .049in across at each end."""

    def build(self):
        od, wall = 22.225 * mm, 1.651 * mm
        for side, z in (("l", 225), ("r", -225)):
            setattr(self, f"rail_{side}", weld.tube((0 * mm, 0 * mm, z * mm), (400 * mm, 0 * mm, z * mm), od=od,
                                                    wall=wall))
        for name, x in (("back", 0), ("front", 400)):
            setattr(self, name, weld.tube((x * mm, 0 * mm, -225 * mm), (x * mm, 0 * mm, 225 * mm), od=19.05 * mm,
                                          wall=1.245 * mm))


def test_a_sling_pulls_its_rails_in_and_bends_them_out_of_the_plane():
    # 1000N spread evenly on a canvas 450mm across and 400mm along, sagging 50mm: H = W L / (8 f) = 1000 x 450 / 400
    # = 1125N a rail, 2.81N/mm along it between the cross rails: out of the plane M = q L^2 / 8 = 56.2N·m at
    # mid-span; in the plane each rail carries 500N spread between the pin and the stop: M = 500 x 400 / 8 = 25N·m;
    # the cross rails each take the rails' end reactions, 1125 / 2 = 562N, end-on
    lk, g, frame, args = beam(links=(Block(), Frame()))
    canvas = mech.Sling(frame, frame.rail_l, frame, frame.rail_r, load=1000 * N, sag=50 * mm, name="canvas")
    got = _by(mech.stands_ok(lk, loads=[canvas], weight=False, **args))
    assert all(c.ok for c in got.values()), {n: c.fix for n, c in got.items() if not c.ok}
    assert "pulls each rail in 1.12kN" in got["canvas"].note
    note = got["members"].note
    assert "25N·m in the plane and 56.2N·m out of it" in note, note
    z = math.pi * (22.225 ** 4 - (22.225 - 2 * 1.651) ** 4) / (32 * 22.225)
    assert float(got["members"].measured[:-3]) == pytest.approx(math.hypot(25e3, 56.25e3) / z, rel=5e-3)  # shown to 3 figures
    assert "562N pushed end-on by a sling's pull" in got["cross rails"].note
    assert "cross rail" in got["buckling"].note  # the cross rails are what is pushed end-on


def test_sling_pull_is_the_cable_theorems():
    w, span, sag = 1300.0, 450.0, 60.0
    even = [(-225 + span * (k + 0.5) / 20, w / 20) for k in range(20)]
    assert sling_pull(even, -225, 225, sag) == pytest.approx(w * span / (8 * sag), rel=1e-12)  # w L^2 / 8 f
    assert sling_pull([(0.0, w)], -225, 225, sag) == pytest.approx(w * span / (4 * sag))  # a point at mid-span
    a, b = 100.0, span - 100.0
    assert sling_pull([(-225 + a, w)], -225, 225, sag) == pytest.approx(w * a * b / (span * sag))  # P a b / (L f)


def test_a_push_on_a_cross_rail_bends_it_between_its_ends():
    # 400N down on the front cross rail at its middle: M = P L / 4 = 400 x 450 / 4 = 45N·m
    lk, g, frame, args = beam(links=(Block(), Frame()))
    got = _by(mech.stands_ok(lk, loads=[mech.Push(frame, (400, 0), (0 * N, -400 * N))], weight=False, **args))
    assert "front of" in got["cross rails"].note and "45N·m across it" in got["cross rails"].note


def test_buckling_follows_en_1993_1_1():
    # Table 6.1/6.2: at lambda-bar 1.0 curve a gives chi 0.666, curve c 0.540 (EN 1993-1-1's tabulated values)
    assert chi(1.0, "a") == pytest.approx(0.6656, abs=5e-4)
    assert chi(1.0, "c") == pytest.approx(0.5399, abs=5e-4)
    assert chi(0.2, "c") == 1.0
    # a 3/4 x .049in steel tube 450mm between pins: I = pi (19.05^4 - 16.56^4) / 64 = 2772mm^4,
    # N_cr = pi^2 x 200000 x 2772 / 450^2 = 27.0kN, A = 69.6mm^2, lambda = sqrt(69.6 x 250 / 27000) = 0.803
    d = 19.05 - 2 * 1.245
    area, inertia = math.pi * (19.05 ** 2 - d ** 2) / 4, math.pi * (19.05 ** 4 - d ** 4) / 64
    nb, n_cr, lam, c = buckling(area, inertia, 450.0, 250.0, 200000.0, "c")
    assert n_cr == pytest.approx(math.pi ** 2 * 200000 * inertia / 450 ** 2)
    assert n_cr == pytest.approx(27.0e3, rel=5e-3) and lam == pytest.approx(0.803, abs=1e-3)
    assert nb == pytest.approx(c * area * 250.0)


def test_bearing_follows_table_3_4():
    # an M8 pin in an 8.4mm hole through 5mm of S235 (f_u 360MPa), e1 = e2 = 10.2mm:
    # alpha_b = min(10.2 / (3 x 8.4), 800 / 360, 1) = 0.4048, k1 = min(2.8 x 10.2 / 8.4 - 1.7, 2.5) = 1.7,
    # F_b,Rd = 1.7 x 0.4048 x 360 x 8 x 5 / 1.25 = 7.93kN
    rd, k1, alpha = bearing_resistance(8.0, 8.4, 5.0, 10.2, 10.2, 360.0, 800.0)
    assert alpha == pytest.approx(10.2 / 25.2) and k1 == pytest.approx(1.7)
    assert rd == pytest.approx(7927, rel=1e-3)
    # far from the end and the edge: alpha_b and k1 at their caps, 1 and 2.5: 2.5 x 360 x 8 x 5 / 1.25 = 28.8kN
    assert bearing_resistance(8.0, 8.4, 5.0, 100.0, 100.0, 360.0, 800.0)[0] == pytest.approx(28800)
    assert bearing_resistance(8.0, 8.4, 5.0, 100.0, None, 360.0, 800.0)[1] == 2.5  # no edge across
    # a weak bolt: alpha_b = f_ub / f_u = 300 / 360
    assert bearing_resistance(8.0, 8.4, 5.0, 100.0, 100.0, 360.0, f_ub=300.0)[2] == pytest.approx(300 / 360)
    # an edge so near that k1 = 2.8 e2 / d0 - 1.7 falls to 0 (e2 = 0.607 d0) and under
    assert bearing_resistance(8.0, 8.4, 5.0, 10.0, 5.0, 360.0, 800.0)[1] == 0.0


def test_a_tubes_shear_beside_a_pin_is_its_net_shear_area():
    # a 1 x .083in tube, an 8mm pin: A = pi (25.4^2 - 21.184^2) / 4 = 154.25mm^2, A_v = 2 A / pi - 2 x 8 x 2.108
    # = 98.20 - 33.73 = 64.47mm^2, V_Rd = 64.47 x 250 / sqrt(3) = 9.31kN
    v, a_v = tube_shear(25.4, 2.108, 8.0, 250.0)
    assert a_v == pytest.approx(64.47, abs=0.01) and v == pytest.approx(64.47 * 250 / math.sqrt(3), rel=1e-4)


class TabPlate(Part):
    """A 5mm steel tab in its own x and y: from x -`left` to 60, y -10 to `top`; its pin's hole at (0, 0) cut by the
    assembly's `Room`."""

    process = "cnc"
    material = "steel"
    left: Length = 11 * mm
    top: Length = 12 * mm
    t: Length = 5 * mm

    def build(self):
        w, h = self.left + 60 * mm, self.top + 10 * mm
        self.body = Box(w, h, self.t).at(30 * mm - self.left / 2, (self.top - 10 * mm) / 2, -self.t / 2)


class Room(Tool):
    def build(self):
        self.body = Cylinder(4.2 * mm, 30 * mm).at(0 * mm, 0 * mm, -15 * mm)


class TabLink(Assembly):
    """The tab and its pin's hole, cut in its own frame (as the chair's links are)."""

    left: Length = 11 * mm
    top: Length = 12 * mm
    t: Length = 5 * mm

    def build(self):
        self.plate = TabPlate(left=self.left, top=self.top, t=self.t)
        self.room = Room()
        self.hole = Cut(self.plate, by=self.room)


class Lever(Assembly):
    """A ground block pinned at (0, 0) to a tab `t` thick resting on the ground's stop at (40, 0); `load` (2000N)
    down at (20, 0)."""

    left: Length = 11 * mm
    top: Length = 12 * mm
    t: Length = 5 * mm
    load: Force = 2000 * N

    def build(self):
        self.ground = Block()
        self.tab = TabLink(left=self.left, top=self.top, t=self.t)
        self.lk = mech.Linkage(self.ground, [mech.LinkPin("a", self.ground, (0, 0), self.tab, (0, 0), d=8 * mm)],
                               drive="a", range=(0 * deg, 10 * deg), normal="-y", name="lever")
        self.lk.place()

    def checks(self):
        yield from mech.stands_ok(self.lk, loads=[mech.Push(self.tab, (20, 0), (0 * N, -self.load))], sides=1,
                               weight=False, feet=[(self.ground, (0, -100)), (self.ground, (400, -100))],
                               stops=[mech.Stop(self.ground, (40, 0), self.tab, (0, 1))], name="lever")


def _pins(**kw):
    found = build(Lever(**kw), Profile())
    return next(c for c in found.checks if c.name == "lever: pins")


def test_a_pins_tab_is_read_along_its_force():
    # the pin holds the tab up, 1000N (half the load, the stop the other half): e1 up to the tab's top 12mm, e2
    # across to its left end 11mm (60mm to its right): alpha_b = 12 / 25.2 = 0.4762, k1 = 2.8 x 11 / 8.4 - 1.7 =
    # 1.967, F_b,Rd = 1.967 x 0.4762 x 400 x 8 x 5 / 1.25 = 11.99kN (steel's f_u, ASTM A36's 400MPa); 1000 / 11990 = 0.0834, under shear's
    # 1000 / 50.27mm^2 = 19.9MPa against 384MPa (0.0518) and Table 3.3's 10.08 / 11 = 0.916, which governs
    pins = _pins()
    assert pins.passed, pins.message
    assert "the tab tab.plate (5mm, Ø8.4mm hole): e1 12.0mm along the force, e2 11.0mm across" in pins.message, pins.message
    assert "bearing 1kN against 12kN" in pins.message, pins.message
    assert float(pins.measured) == pytest.approx(10.08 / 11, abs=2e-3)


def test_eye_plate_follows_table_3_9():
    # 1000N on a 5mm S235-ish plate (f_y 250), d0 8.4: F / (2 t f_y) = 1000 / 2500 = 0.4mm; a >= 0.4 + 5.6 = 6.0mm,
    # c >= 0.4 + 2.8 = 3.2mm
    a, c = eye_plate(1000.0, 5.0, 8.4, 250.0)
    assert a == pytest.approx(6.0) and c == pytest.approx(3.2)


def test_a_tab_meeting_table_3_3_can_fail_table_3_9():
    # its top 10.2mm over the hole: Table 3.3's 10.08 / 10.2 = 0.988 passes; at 4000N the pin holds 2000N up:
    # a = 10.2 - 4.2 = 6.0mm ahead of the hole against 2000 / (2 x 5 x 250) + 5.6 = 6.4mm: 6.4 / 6.0 = 1.067
    pins = _pins(top=10.2 * mm, left=20 * mm, load=4000 * N)
    assert not pins.passed and float(pins.measured) == pytest.approx(6.4 / 6.0, abs=5e-3), pins.message
    assert "a pin plate's a 6.0mm ahead of the hole" in pins.message and "Table 3.9" in pins.message
    # 10mm thick: 2000 / 5000 + 5.6 = 6.0mm, 6.0 / 6.0 = 1.0 (the hole's 2 d0 / 3 stays whatever the thickness)
    assert float(_pins(top=10.2 * mm, left=20 * mm, load=4000 * N, t=10 * mm).measured) == pytest.approx(1.0, abs=2e-3)


def test_a_pins_tab_short_of_table_3_3s_edge_fails():
    # its left end 9mm from the hole's axis: under 1.2 x 8.4 = 10.08mm, 10.08 / 9 = 1.12
    pins = _pins(left=9 * mm)
    assert not pins.passed and float(pins.measured) == pytest.approx(1.12, abs=2e-3), pins.message
    # its top 9mm over it instead: e1 short along the force
    pins = _pins(top=9 * mm)
    assert not pins.passed and "e1 9.0mm along the force" in pins.message, pins.message


@pytest.mark.parametrize("make, message", [
    (lambda b, f: mech.Push(b, (0, 0), (0, 0), z=1 * mm, side=0.5), "not both"),
    (lambda b, f: mech.Push(b, (0, 0), (0, 0), side=2), "Push side"),
    (lambda b, f: mech.Sling(f, f.rail_l, f, f.back, load=10 * N, sag=10 * mm), "lies in the plane and"),
    (lambda b, f: mech.Sling(f, f.rail_l, f, f.rail_r, load=10 * N, sag=0 * mm), "sag"),
    (lambda b, f: mech.Sling(f, f.rail_l, b, f.rail_r, load=10 * N, sag=10 * mm), "no tube of"),
])
def test_bad_loads_are_refused(make, message):
    with pytest.raises(Exception, match=message):
        make(Block(), Frame())


@pytest.mark.parametrize("kw, message", [
    (dict(sides=3), "sides is 2"),
    (dict(curve="z"), "curve"),
    (dict(weight=True), "inside checks"),
    (dict(weight="heavy"), "weight is True"),
])
def test_stands_refuses_bad_arguments(kw, message):
    lk, g, b, args = beam()
    with pytest.raises(Exception, match=message):
        mech.stands_ok(lk, loads=[mech.Push(b, (200, 0), (0 * N, -10 * N))], **args, **kw)


def test_a_push_across_a_link_with_no_tubes_is_refused():
    lk, g, b, args = beam()
    with pytest.raises(Exception, match="give side="):
        mech.stands_ok(lk, loads=[mech.Push(b, (200, 0), (0 * N, -10 * N), z=50 * mm)], weight=False, **args)


def test_a_sling_between_crossing_rails_pulls_them_together_in_the_plane():
    # a deck chair's canvas from one frame's back cross rail to the other's front one, 400mm apart in the plane:
    # 800N down, sagging 50mm: H = W L / (8 f) = 800 x 400 / 400 = 800N along the line between them
    lk, g, frame, args = beam(links=(Frame(), Frame()))
    canvas = mech.Sling(frame, frame.back, g, g.front, load=800 * N, sag=50 * mm, name="deck canvas")
    got = _by(mech.stands_ok(lk, loads=[canvas], weight=False, **args))
    assert got["held"].ok and "pulls them together 800N" in got["deck canvas"].note
    # each rail carries half the load and the pull, spread across it: M = w L^2 / 8 = |(800, -400)| x 450 / 8
    assert f"{math.hypot(800, 400) * 450 / 8 / 1000:.3g}N·m across it" in got["cross rails"].note


def test_a_padded_sling_between_crossing_rails_pulls_by_its_pads_moment():
    # the deck chair's canvas under a 100 x 100mm pad at mid-span instead: M0 = W/2 x L/2 - W/2 x pad/4 =
    # 400 x 200 - 400 x 25 = 70N·m (the pad's cells' mean lever from the middle is a quarter of it), H = M0 / sag =
    # 1.4kN; even over the canvas it was 800N, a point load at mid-span would be 1.6kN
    lk, g, frame, args = beam(links=(Frame(), Frame()))
    canvas = mech.Sling(frame, frame.back, g, g.front, load=800 * N, sag=50 * mm, at=(200, 0), pad=(100 * mm, 100 * mm),
                        name="deck canvas")
    got = _by(mech.stands_ok(lk, loads=[canvas], weight=False, **args))
    note = got["deck canvas"].note
    assert got["held"].ok and "on a 100 x 100mm pad" in note and "pulls them together 1.4kN" in note, note


def test_a_tiny_load_on_a_strut_leaves_its_buckling_length_alone():
    # the frame pushed end-on 1000N at the stop's end: its rails are pushed between the pin (0) and the stop (400),
    # one span of 400mm; a 0.001N push halfway along is a load, not a restraint, and changes nothing
    lk, g, frame, args = beam(links=(Block(), Frame()))
    end = mech.Push(frame, (400, 0), (-1000 * N, 0 * N))
    plain = _by(mech.stands_ok(lk, loads=[end], weight=False, **args))["buckling"]
    tiny = _by(mech.stands_ok(lk, loads=[end, mech.Push(frame, (200, 0), (0 * N, -0.001 * N))], weight=False,
                           **args))["buckling"]
    assert "over 400mm" in plain.note and "0 to 400mm along it" in plain.note, plain.note
    assert tiny.measured == plain.measured and "over 400mm" in tiny.note, tiny.note


class SteelTube(weld.Tube):
    material = "steel"


class Base(Part):
    material = "steel"

    def build(self):
        self.body = Box(400 * mm, 20 * mm, 10 * mm).at(200 * mm, -50 * mm, -5 * mm)  # 628g, its centre (200, -50, 0)


class Slab(Part):
    material = "steel"

    def build(self):
        self.body = Box(100 * mm, 20 * mm, 40 * mm)  # 628g, its centre 20mm up its own z


class Arm(Assembly):
    """Side tubes at z = -+100 and a steel block off the middle, at z 60."""

    def build(self):
        for side, z in (("l", -100), ("r", 100)):
            setattr(self, f"rail_{side}", weld.tube((0 * mm, 0 * mm, z * mm), (400 * mm, 0 * mm, z * mm),
                                                    od=25.4 * mm, wall=2 * mm, cls=SteelTube))
        self.block = Slab()
        self.block.at(200 * mm, 0 * mm, 40 * mm)  # its centre (200, 0, 60)


class Rig(Assembly):
    """The beam built: its linkage's plane origin off the assembly's, at (50, 0, 30)."""

    def build(self):
        self.base, self.arm = Base(), Arm()
        self.lk = mech.Linkage(self.base, [mech.LinkPin("a", self.base, (0, 0), self.arm, (0, 0))], drive="a",
                               range=(0 * deg, 10 * deg), normal="-y", origin=(50, 0, 30), name="rig")
        self.lk.place()

    def checks(self):
        yield from mech.stands_ok(self.lk, loads=[mech.Push(self.arm, (200, 0), (0 * N, 0 * N))],
                               feet=[(self.base, (0, -100)), (self.base, (400, -100))],
                               stops=[mech.Stop(self.base, (400, 0), self.arm, (0, 1))], name="rig")


def test_its_own_weight_is_read_from_the_build_off_the_middle():
    from aicad import build

    # steel 7.85g/cm^3: the block 100 x 20 x 40 = 80cm^3, 628g at z 60; each tube pi (25.4^2 - 21.4^2) / 4 x 400 =
    # 58.81cm^3, 461.7g, at z -+100; the arm 1551.4g with its centre at z = 628 x 60 / 1551.4 = 24.29, u 200
    # (the middle of the pin at 0 and the stop at 400); the + side (-y, z +100) takes (24.29 + 100) / 200 = 0.621
    # of it. The stop bears half each side's share: 15.214N / 2 x 0.621 = 4.73N, and x 0.379 = 2.88N.
    # The base, 628g (6.159N) at u 200, no tubes: split evenly. Each foot takes half its side's, the lighter
    # (+y) side's (6.159 / 2 + 15.214 x 0.379) / 2 = 4.42N
    got = _by([c for c in build(Rig()).checks if c.name.startswith("rig:")])
    arm = (0.08 * 7.85 + 2 * math.pi * (25.4 ** 2 - 21.4 ** 2) / 4 * 0.4 * 7.85 / 1000) * G / 1000 * 1000
    share = (0.08 * 7.85 * 1000 * 60 / (arm / G * 1000) + 100) / 200
    stop = next(c for n, c in got.items() if n.startswith("stop"))
    lo, hi = (float(t.split("N")[0]) for t in stop.message.split("bears ")[1].split(", "))
    assert lo == pytest.approx(arm / 2 * share, rel=2e-3) and hi == pytest.approx(arm / 2 * (1 - share), rel=2e-3)
    assert lo == pytest.approx(4.73, abs=0.01) and hi == pytest.approx(2.88, abs=0.01)
    feet = got["on its feet"].message
    assert "takes 4.42N" in feet and "(+y side)" in feet, feet
    assert "split evenly between the sides: base" in got["held"].message


def test_a_soft_bolt_lowers_its_tabs_bearing(monkeypatch):
    """Table 3.4's alpha_b is at most the bolt's own f_ub over the plate's f_u: the bolt whose shear is rated is the
    one whose bearing is (#213). At 100MPa on 400: 0.25 in place of the end distance's 0.476."""
    from aicad.kits.mech import stands

    monkeypatch.setattr(stands, "_bolt_grade", lambda pin: (100.0, " (a soft bolt)"))
    pins = _pins()
    assert f"bearing 1kN against {1.967 * 0.25 * 400 * 8 * 5 / 1.25 / 1000:.3g}kN" in pins.message, pins.message


def test_a_stand_with_no_feet_is_refused():
    base = Lever()
    base.record()
    with pytest.raises(mech.LinkageError, match="at least one foot"):
        mech.stands_ok(base.lk, loads=[mech.Push(base.tab, (0, 0), (0, -100))], feet=())
