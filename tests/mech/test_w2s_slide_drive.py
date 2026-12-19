"""A slide drives a linkage (#34.2, W2 spec §2.6): `Linkage(drive=<a LinkSlide's name>)` takes a length coordinate.
A rocker worked by a hydraulic cylinder (its barrel on a trunnion in the frame, its rod's eye pinned to the rocker):
the solve against the closed form, the poses and labels in mm, `to()`, a catch at a length, `turns_ok` passing and
a seeded clash found, the animation's span in mm, and a lead screw's turn (a `Swing`) tied to drive it."""
import math

import pytest

from aicad import Assembly, Box, Cylinder, Datum, Length, Part, build, deg, mm
from aicad.kits import mech
from aicad.kits.mech import LinkageError
from aicad.kits.mech.tie import TieError

TRUNNION, EYE, PIVOT = (0.0, 0.0), (150.0, 0.0), (150.0, -80.0)
ARM = 80.0  # the rocker, pivot to eye


def rocker_turn(s: float) -> float:
    """The rocker's turn (deg) with the rod `s` mm out of where it is built: the eye `150 + s` from the trunnion on
    a circle of `ARM` about the pivot (the rocker's turn is minus the eye's angle off the pivot's vertical)."""
    d = 150.0 + s
    cx, cy = PIVOT
    k = (d * d - (cx * cx + cy * cy) - ARM * ARM) / (2 * ARM)
    alpha = math.atan2(-cy, cx)
    return -math.degrees(alpha + math.asin(k / math.hypot(cx, cy)))


class Blk(Part):
    def build(self):
        self.b = Box(5 * mm, 5 * mm, 5 * mm)


def rocker_linkage(**kw):
    f, barrel, rod, rocker = Blk(), Blk(), Blk(), Blk()
    kw.setdefault("range", (-40 * mm, 40 * mm))
    lk = mech.Linkage(f, [mech.LinkPin("trunnion", f, TRUNNION, barrel, TRUNNION),
                          mech.LinkPin("eye", rod, EYE, rocker, EYE),
                          mech.LinkPin("pivot", f, PIVOT, rocker, PIVOT)],
                      slides=[mech.LinkSlide("ram", rod, EYE, barrel, TRUNNION, along=(1, 0))],
                      drive="ram", name="rocker", **kw)
    return lk, (f, barrel, rod, rocker)


def test_the_slide_drives_the_rocker_to_the_closed_form():
    lk, (f, barrel, rod, rocker) = rocker_linkage()
    assert (lk.unit, lk.dim, lk.tie_unit) == ("mm", "length", "mm")
    for s in [x / 2 for x in range(-80, 81, 3)]:
        assert lk.travel("ram", s) == pytest.approx(150.0 + s, abs=1e-6), s
        assert lk.pose(rocker, s)[2] == pytest.approx(rocker_turn(s), abs=1e-6), s
        for pin in lk.pins:
            assert math.dist(lk.point(pin.a, pin.pa, s), lk.point(pin.b, pin.pb, s)) < 1e-6
        # the rod keeps its turn on the barrel, and its eye stays on the barrel's line
        assert lk.pose(rod, s)[2] == pytest.approx(lk.pose(barrel, s)[2], abs=1e-9)


def test_its_coordinate_reads_and_says_lengths():
    lk, _ = rocker_linkage(at=10 * mm)
    assert lk.at == 10.0 and lk.span.dim == "length" and lk.span.value == 80.0
    assert lk.label(12.5) == "rocker at 12.5mm"
    assert lk.to(20 * mm).label == "rocker at 20mm"
    assert lk.solve(25 * mm) == lk.solve(25.0)
    assert "-40mm to 40mm" in repr(lk)


@pytest.mark.parametrize("kw, message", [
    (dict(range=(0 * deg, 30 * deg)), "Linkage range is 0deg, but rocker is driven by slide ram.s displacement"),
    (dict(at=5 * deg), "Linkage at is 5deg, but .* give it as a length"),
    (dict(range=(5 * mm, 30 * mm)), "leaves out 0"),
    (dict(at=50 * mm), "at 50mm lies outside its range -40mm to 40mm"),
])
def test_a_slide_drive_refuses_angles_and_a_range_off_its_zero(kw, message):
    with pytest.raises(LinkageError, match=message) as err:
        rocker_linkage(**kw)
    assert err.value.code == "bad-linkage"


def test_a_pin_drive_refuses_a_length_and_to_out_of_range():
    lk, _ = rocker_linkage()
    with pytest.raises(LinkageError, match="Linkage.to 60mm lies outside"):
        lk.to(60 * mm)
    with pytest.raises(LinkageError, match="Linkage.to"):
        lk.to(10 * deg)


def test_a_toggle_ends_the_slide_drive():
    # the eye reaches at most 170 + 80 = 250mm from the trunnion: the rod 100mm out locks the rocker in line
    lk, _ = rocker_linkage(range=(-40 * mm, 110 * mm))
    with pytest.raises(LinkageError, match=r"(lock|do not close) .* at 1\d\d?(\.\d+)?mm"):
        lk.solve(110)


def test_a_catch_on_a_slide_drive_is_a_length():
    f, barrel, rod, rocker = Blk(), Blk(), Blk(), Blk()
    pins = [mech.LinkPin("trunnion", f, TRUNNION, barrel, TRUNNION), mech.LinkPin("eye", rod, EYE, rocker, EYE),
            mech.LinkPin("pivot", f, PIVOT, rocker, PIVOT)]
    slides = [mech.LinkSlide("ram", rod, EYE, barrel, TRUNNION, along=(1, 0))]
    c = mech.Catch("end", rocker, EYE, f, at=40 * mm, parts=[(rocker, f)])
    lk = mech.Linkage(f, pins, slides=slides, drive="ram", range=(-40 * mm, 40 * mm), catches=[c])
    assert (c.at, c.engage, c.unit) == (40.0, 1.0, "mm")
    bad = mech.Catch("end", rocker, EYE, f, at=40 * deg, parts=[(rocker, f)])
    with pytest.raises(LinkageError, match="Catch end at is 40deg, but linkage is driven by slide ram"):
        mech.Linkage(f, pins, slides=slides, drive="ram", range=(-40 * mm, 40 * mm), catches=[bad])
    assert lk.catches == (c,)


def test_stands_keeps_refusing_a_linkage_with_slides():
    lk, (f, barrel, rod, rocker) = rocker_linkage()
    from aicad import N

    with pytest.raises(LinkageError, match="ram\\) are not modelled yet"):
        mech.stands_ok(lk, loads=[mech.Push(rocker, EYE, (0 * N, -100 * N))], feet=[(f, (0, 0))])


# --- built: placed, swept, a clash found, animated, tied to a lead screw's turn ----------------------------------


class Frame(Part):
    """A plate under the trunnion and the pivot (z 0 to 5); `blocked`: a post standing on it up through the rocker's
    layer, in the rocker's swing near the rod's full stroke (clear of the rod's line)."""

    blocked = False

    def build(self):
        self.plate = Box(215 * mm, 110 * mm, 5 * mm).at(92.5 * mm, -40 * mm, 0 * mm)
        if self.blocked:
            self.post = Box(10 * mm, 10 * mm, 23 * mm).at(180 * mm, -30 * mm, 0 * mm)


class BlockedFrame(Frame):
    blocked = True


class Barrel(Part):
    def build(self):
        self.tube = Box(100 * mm, 16 * mm, 5 * mm).at(50 * mm, 0 * mm, 6 * mm)


class Rod(Part):
    def build(self):
        self.rod = Box(120 * mm, 8 * mm, 5 * mm).at(100 * mm, 0 * mm, 12 * mm)


class Rocker(Part):
    def build(self):
        self.arm = Box(12 * mm, 100 * mm, 5 * mm).at(150 * mm, -40 * mm, 18 * mm)


class Rig(Assembly):
    ram: Length = 0 * mm
    frame_class = Frame

    def make(self):
        self.frame = self.frame_class()
        self.barrel, self.rod, self.rocker = Barrel(), Rod(), Rocker()
        self.lk = mech.Linkage(self.frame, [
            mech.LinkPin("trunnion", self.frame, TRUNNION, self.barrel, TRUNNION),
            mech.LinkPin("eye", self.rod, EYE, self.rocker, EYE),
            mech.LinkPin("pivot", self.frame, PIVOT, self.rocker, PIVOT)],
            slides=[mech.LinkSlide("ram", self.rod, EYE, self.barrel, TRUNNION, along=(1, 0),
                                   guides=[(self.rod, self.barrel)])],
            drive="ram", range=(-40 * mm, 40 * mm), at=self.ram, name="rocker")

    def build(self):
        self.make()
        self.lk.place()
        self.port("ram_motion", self.lk)

    def checks(self):
        yield mech.turns_ok(self, self.lk)


class Blocked(Rig):
    frame_class = BlockedFrame


def test_built_at_a_length_the_rocker_stands_where_the_solve_puts_it():
    from aicad.kernel.measure_expr import measure

    result = build(Rig(ram=25 * mm))
    turn = math.radians(rocker_turn(25.0))
    lk = result.built.part.lk
    u, v, f = lk.pose(result.built.part.rocker)
    assert f == pytest.approx(math.degrees(turn), abs=1e-6)
    box = measure(result, "rig.rocker.bbox")
    eye = lk.point(result.built.part.rocker, EYE)
    assert math.hypot(*eye) == pytest.approx(175.0, abs=1e-6)
    assert box["location"][2] == pytest.approx(20.5, abs=1e-6)


def test_turns_sweeps_the_stroke_and_finds_a_seeded_clash():
    result = build(Rig(), level="heavy")
    sweep = next(c for c in result.checks if c.name == "turns(rocker)")
    assert sweep.passed, sweep.message
    assert "rocker at -40mm to rocker at 40mm" in sweep.message
    blocked = build(Blocked(), level="heavy")
    sweep = next(c for c in blocked.checks if c.name == "turns(rocker)")
    assert not sweep.passed
    # the post meets the rocker's edge with the rod some 26mm out (the rocker's 12mm width round its swing)
    assert "at rocker at 25.7" in sweep.message and "blocked.frame and blocked.rocker" in sweep.message, sweep.message


def test_animate_spans_the_stroke_in_mm():
    from aicad.kernel.animate import animate

    result = build(Rig())
    (out,) = animate(result, "ram_motion", views=("top",), size=(200, 150), frames=5)
    assert out.motions == (("ram_motion", -40.0, 40.0, "mm"),)
    assert out.png.startswith(b"\x89PNG")


class Bearing(Part):
    """A bearing block off to the side, its axis (z) the lead screw's."""

    def build(self):
        self.block = Box(20 * mm, 20 * mm, 5 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, 5 * mm), normal="+z")
        self.port("axis", self.axis_frame)


class Wheel(Part):
    """The lead screw's hand wheel, turned about the bearing's axis."""

    def build(self):
        self.rim = Cylinder(15 * mm, 4 * mm).at(0 * mm, 0 * mm, 6 * mm)


LEAD = 8.0  # mm per turn of the screw


class ScrewRig(Rig):
    """The rocker's ram worked by a lead screw: its wheel a `Swing` of ten turns, the ram tied at `LEAD` mm a turn,
    from -40mm."""

    def build(self):
        self.make()
        self.bearing = Bearing().at(-80 * mm, 120 * mm, 0 * mm)
        self.wheel = Wheel().at(-80 * mm, 120 * mm, 0 * mm)
        self.turn = mech.Swing(self.wheel, about=self.bearing.axis, range=(0 * deg, 3600 * deg), rides=[self.bearing])
        self.tied = mech.tie(self.lk, to=self.turn, ratio=LEAD / 360, phase=-40 * mm)
        self.lk.place()
        self.port("ram_motion", self.lk)

    def checks(self):
        yield mech.turns_ok(self, self.turn)


def test_a_lead_screws_turn_drives_the_slide():
    result = build(ScrewRig(ram=-40 * mm), level="heavy")
    rig = result.built.part
    lk, turn = rig.lk, rig.turn
    assert lk.tie.driver is turn and lk.tie.ratio == pytest.approx(LEAD / 360)
    assert (lk.lo, lk.hi, lk.at) == pytest.approx((-40.0, 40.0, -40.0))
    moved = dict((id(p), m) for p, m in turn.to(1800 * deg).moves)
    want = rocker_turn(0.0) - rocker_turn(-40.0)  # five turns: the rod 40mm out, at 0
    assert moved[id(rig.rocker)].turn == pytest.approx(want, abs=1e-6)
    sweep = next(c for c in result.checks if c.name.startswith("turns("))
    assert sweep.passed, sweep.message
    assert "wheel at 0deg to wheel at 3600deg" in sweep.message and "with rocker at 0.0222222x + -40mm" in sweep.message, \
        sweep.message


def test_a_tie_in_deg_to_a_slide_drive_needs_its_ratio():
    class Bad(ScrewRig):
        def build(self):
            self.make()
            self.bearing = Bearing().at(-80 * mm, 120 * mm, 0 * mm)
            self.wheel = Wheel().at(-80 * mm, 120 * mm, 0 * mm)
            self.turn = mech.Swing(self.wheel, about=self.bearing.axis, range=(0 * deg, 3600 * deg))
            mech.tie(self.lk, to=self.turn)

    (d,) = [d for d in build(Bad()).diagnostics if d.level == "error"]
    assert d.code == TieError.code and "rocker moves in mm and wheel in deg: give the ratio" in d.message, d


def test_a_slide_driven_linkage_drives_a_swing():
    """As a driver: a pointer turned 2deg per mm of the ram."""

    class Driver(Rig):
        def build(self):
            self.make()
            self.bearing = Bearing().at(-80 * mm, 120 * mm, 0 * mm)
            self.wheel = Wheel().at(-80 * mm, 120 * mm, 0 * mm)
            self.turn = mech.Swing(self.wheel, about=self.bearing.axis, range=None, rides=[self.bearing])
            mech.tie(self.turn, to=self.lk, ratio=2.0)
            self.lk.place()

        def checks(self):
            yield mech.turns_ok(self, self.lk)

    result = build(Driver(ram=-40 * mm))
    turn = result.built.part.turn
    assert (turn.lo, turn.hi, turn.at) == pytest.approx((-80.0, 80.0, -80.0))
    moved = dict((id(p), m) for p, m in result.built.part.lk.to(10 * mm).moves)
    assert moved[id(turn.part)].degrees == pytest.approx(100.0)  # from -80deg, where it is built, to 20deg


@pytest.mark.parametrize("hi", [90.0, 99.0, 99.9, 99.99])
def test_the_rate_bound_reads_a_dead_centres_rate_at_the_range_end(hi):
    """The ram's toggle is at 100mm (the eye in line with the rocker): its turn rate climbs toward it, and the sweep's
    bound (`Linkage.rates`) must hold at the range's end, not only on the chord before it (which fell 6x short at
    99.99mm)."""
    lk, (f, barrel, rod, rocker) = rocker_linkage(range=(-40 * mm, hi * mm))
    w = lk.rates()[id(rocker)][0] / (lk.hi - lk.lo)
    h = 1e-6
    true = math.radians(abs(rocker_turn(hi) - rocker_turn(hi - h))) / h
    assert true <= w <= 1.5 * true, (true, w)


def test_a_range_ending_at_a_dead_centre_is_refused_for_its_rates():
    lk, _ = rocker_linkage(range=(-40 * mm, 99.999 * mm))
    with pytest.raises(LinkageError, match="too near a toggle .* end the range further from it"):
        lk.rates()
