"""`mech.stands`, round two (loads from the model, spec section B): each link's own weight, loads off the middle split
between the sides, a canvas slung between two rails, the cross rails as beams, tube buckling (EN 1993-1-1 6.3.1) and
a round tube's crushing at a pin (EN 1993-1-8 Table 7.2), each against a hand calculation."""
import math

import pytest

from aicad import Assembly, Box, N, Part, deg, kg, mm
from aicad.kits import mech, weld
from aicad.kits.mech.stands import _chord_face, buckling, chi, sling_pull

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
    lk = mech.Linkage(g, [mech.Pin("a", g, (0, 0), b, (0, 0), d=8 * mm)], drive="a", range=(0 * deg, 10 * deg),
                      normal="-y", name="beam")
    return lk, g, b, dict(feet=[(g, (0, -100)), (g, (400, -100))], stops=[mech.Stop(g, (400, 0), b, (0, 1))])


def _newtons(text: str) -> float:
    value = text.split()[-1] if " " in text else text
    return float(value[:-2]) * 1000 if value.endswith("kN") else float(value[:-1])


def test_each_links_own_weight_is_held_at_its_centre():
    # the beam 10kg at its middle (200, 0), the ground 5kg at (200, -50), one plane:
    # the stop bears half the beam's weight, 98.07 / 2 = 49.0N; each foot half of both, (98.07 + 49.03) / 2 = 73.5N
    lk, g, b, args = beam()
    got = _by(mech.stands(lk, loads=[mech.Push(b, (200, 0), (0 * N, 0 * N))], sides=1,
                          weight={b: (10 * kg, (200, 0)), g: (5 * kg, (200, -50))}, **args))
    assert got["held"].ok and "its own weight 147N" in got["held"].note
    stop = next(c for n, c in got.items() if n.startswith("stop"))
    assert _newtons(stop.note) == pytest.approx(10 * G / 2, rel=1e-3)
    assert "takes 73.5N" in got["on its feet"].note
    gone = _by(mech.stands(lk, loads=[mech.Push(b, (200, 0), (0 * N, 0 * N))], sides=1, weight=False, **args))
    assert "weight=False" in gone["held"].note


def test_a_link_with_no_tubes_splits_its_weight_evenly_and_says_so():
    lk, g, b, args = beam()
    got = _by(mech.stands(lk, loads=[mech.Push(b, (200, 0), (0 * N, 0 * N))], weight={b: (10 * kg, (200, 0))},
                          **args))
    stop = next(c for n, c in got.items() if n.startswith("stop"))
    assert stop.note == "bears 24.5N a side"  # 98.07N / 2 at the stop, halved between the sides
    assert "split evenly between the sides" in got["held"].note


def test_a_load_off_the_middle_is_split_by_lever():
    # 1000N at the beam's middle, 0.8 of the way to the +normal side: the stop bears half of each side's share,
    # 400N on the + side (-y, the plane's normal) and 100N on the other
    lk, g, b, args = beam()
    got = _by(mech.stands(lk, loads=[mech.Push(b, (200, 0), (0 * N, -1000 * N), side=0.8)], weight=False, **args))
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
    got = _by(mech.stands(lk, loads=[canvas], weight=False, **args))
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
    got = _by(mech.stands(lk, loads=[mech.Push(frame, (400, 0), (0 * N, -400 * N))], weight=False, **args))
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


def test_a_tubes_crushing_at_a_pin_is_table_7_2s_chord_face():
    # a 1 x .065in tube, an 8mm pin: beta = 8 / 25.4 = 0.315, gamma = 25.4 / 3.302 = 7.69,
    # N_Rd = 7.69^0.2 x 250 x 1.651^2 (2.8 + 14.2 x 0.315^2) = 1.504 x 681.4 x 4.209 = 4.31kN with no compression
    rd, beta, gam = _chord_face(25.4, 1.651, 8.0, 250.0, 0.0)
    assert beta == pytest.approx(0.315, abs=1e-3) and gam == pytest.approx(7.69, abs=1e-2)
    assert rd == pytest.approx(gam ** 0.2 * 250 * 1.651 ** 2 * (2.8 + 14.2 * beta ** 2))
    assert rd == pytest.approx(4.31e3, rel=5e-3)
    # half its yield in compression: k_p = 1 - 0.3 x 0.5 x 1.5 = 0.775
    assert _chord_face(25.4, 1.651, 8.0, 250.0, 125.0)[0] == pytest.approx(0.775 * rd)


@pytest.mark.parametrize("make, message", [
    (lambda b, f: mech.Push(b, (0, 0), (0, 0), z=1 * mm, side=0.5), "not both"),
    (lambda b, f: mech.Push(b, (0, 0), (0, 0), side=2), "Push side"),
    (lambda b, f: mech.Sling(f, f.rail_l, f, f.back, load=10 * N, sag=10 * mm), "lies in the plane and"),
    (lambda b, f: mech.Sling(f, f.rail_l, f, f.rail_r, load=10 * N, sag=0 * mm), "sag"),
    (lambda b, f: mech.Sling(f, f.rail_l, b, f.rail_r, load=10 * N, sag=10 * mm), "no tube of"),
    (lambda b, f: mech.Sling(f, f.back, f, f.front, load=10 * N, sag=10 * mm, pad=100 * mm), "pad= and z="),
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
        mech.stands(lk, loads=[mech.Push(b, (200, 0), (0 * N, -10 * N))], **args, **kw)


def test_a_push_across_a_link_with_no_tubes_is_refused():
    lk, g, b, args = beam()
    with pytest.raises(Exception, match="give side="):
        mech.stands(lk, loads=[mech.Push(b, (200, 0), (0 * N, -10 * N), z=50 * mm)], weight=False, **args)


def test_a_sling_between_crossing_rails_pulls_them_together_in_the_plane():
    # a deck chair's canvas from one frame's back cross rail to the other's front one, 400mm apart in the plane:
    # 800N down, sagging 50mm: H = W L / (8 f) = 800 x 400 / 400 = 800N along the line between them
    lk, g, frame, args = beam(links=(Frame(), Frame()))
    canvas = mech.Sling(frame, frame.back, g, g.front, load=800 * N, sag=50 * mm, name="deck canvas")
    got = _by(mech.stands(lk, loads=[canvas], weight=False, **args))
    assert got["held"].ok and "pulls them together 800N" in got["deck canvas"].note
    # each rail carries half the load and the pull, spread across it: M = w L^2 / 8 = |(800, -400)| x 450 / 8
    assert f"{math.hypot(800, 400) * 450 / 8 / 1000:.3g}N·m across it" in got["cross rails"].note


def test_a_tiny_load_on_a_strut_leaves_its_buckling_length_alone():
    # the frame pushed end-on 1000N at the stop's end: its rails are pushed between the pin (0) and the stop (400),
    # one span of 400mm; a 0.001N push halfway along is a load, not a restraint, and changes nothing
    lk, g, frame, args = beam(links=(Block(), Frame()))
    end = mech.Push(frame, (400, 0), (-1000 * N, 0 * N))
    plain = _by(mech.stands(lk, loads=[end], weight=False, **args))["buckling"]
    tiny = _by(mech.stands(lk, loads=[end, mech.Push(frame, (200, 0), (0 * N, -0.001 * N))], weight=False,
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
        self.lk = mech.Linkage(self.base, [mech.Pin("a", self.base, (0, 0), self.arm, (0, 0))], drive="a",
                               range=(0 * deg, 10 * deg), normal="-y", origin=(50, 0, 30), name="rig")
        self.lk.place()

    def checks(self):
        yield from mech.stands(self.lk, loads=[mech.Push(self.arm, (200, 0), (0 * N, 0 * N))],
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
