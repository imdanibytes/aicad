"""Events (one motion state, W2 spec §2.5, #83): `mech.event` and `mech.before_ok`.

The rig: a carriage sliding along +x from 0 to 100mm (built at 20mm), a 50mm bar turning about +z from 0 to 180deg
with a tip port at its end, and a cam slide tied to the bar's turn at 0.5mm per degree: events read on the slide in
mm, on the bar in degrees, and on the tied slide in the bar's degrees."""
import math

import pytest

from aicad import Assembly, Box, Datum, Part, build, deg, mm
from aicad.core.graph import ModelError
from aicad.kits import mech
from aicad.kits.mech.events import Event


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.nose_at = Datum.frame(at=(5 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("nose", self.nose_at)


class Bar(Part):
    def build(self):
        self.body = Box(50 * mm, 6 * mm, 6 * mm).at(25 * mm, 0 * mm, 0 * mm)
        self.pivot_at = Datum.frame(at=(0 * mm, 0 * mm, 3 * mm), normal="+z")
        self.tip_at = Datum.frame(at=(50 * mm, 0 * mm, 3 * mm), normal="+x")
        self.port("pivot", self.pivot_at)
        self.port("tip", self.tip_at)


class Rig(Assembly):
    """The module docstring's rig; `cases` its events and before_ok calls, as `(a, b, kwargs)` naming events."""

    cases = ()

    def build(self):
        self.carriage = Block().at(20 * mm, 0 * mm, 0 * mm)
        self.bar = Bar().at(0 * mm, 100 * mm, 0 * mm)
        self.follower = Block().at(0 * mm, -100 * mm, 0 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(0 * mm, 100 * mm), at=20 * mm)
        self.turn = mech.Swing(self.bar, about=self.bar.pivot, range=(0 * deg, 180 * deg))
        self.lift = mech.Slide(self.follower, along="+y", range=(0 * mm, 90 * mm))
        mech.tie(self.lift, to=self.turn, ratio=0.5)

    def events(self):
        e = {
            # the carriage's origin (its x 20mm as built) at x 40 and 70: slide 40mm and 70mm
            "at 40": mech.event("at 40", self.slide, self.carriage, along="+x", reaches=40 * mm),
            "at 70": mech.event("at 70", self.slide, self.carriage, along="+x", reaches=70 * mm),
            "nose at 70": mech.event("nose at 70", self.slide, self.carriage.nose, along="+x", reaches=70 * mm),
            "never": mech.event("never", self.slide, self.carriage, along="+x", reaches=200 * mm),
            "already": mech.event("already", self.slide, self.carriage, along="+x", reaches=-10 * mm),
            # the bar's tip crosses the plane x = 25 (at 60deg) and the half-plane at 120deg
            "tip at 60": mech.event("tip at 60", self.turn, self.bar.tip, along="-x", reaches=-25 * mm),
            "tip at 120": mech.event("tip at 120", self.turn, self.bar.tip, along=(-math.sin(math.radians(120)),
                                                                                  math.cos(math.radians(120)), 0),
                                     reaches=100 * math.cos(math.radians(120)) * mm),
            # the follower rises 0.5mm a degree: at y -100 + 30 at 60deg of the bar
            "lift 30": mech.event("lift 30", self.lift, self.follower, along="+y", reaches=-70 * mm),
        }
        return e

    def checks(self):
        e = self.events()
        for a, b, kw in self.cases:
            yield mech.before_ok(e[a], e[b], **kw)


def run(*cases):
    r = build(type("Rig", (Rig,), {"cases": tuple(cases)})())
    return [c for c in r.checks]


def test_a_slide_event_before_another():
    [c] = run(("at 40", "at 70", {}))
    assert c.passed and c.name == "at 40 before at 70", c.message
    assert c.message == "at 40 at carriage 40mm; at 70 at carriage 70mm: 30mm apart", c.message
    assert float(c.measured.value) == pytest.approx(30.0, abs=1e-3)


def test_a_port_is_read_where_it_stands():
    [c] = run(("nose at 70", "at 70", {}))  # the nose 5mm ahead of the origin: 5mm sooner
    assert c.passed and float(c.measured.value) == pytest.approx(5.0, abs=1e-3), c.message


def test_the_margin_is_held():
    [ok, short] = run(("at 40", "at 70", {"margin": 29.999 * mm}), ("at 40", "at 70", {"margin": 31 * mm}))
    assert ok.passed, ok.message
    assert not short.passed and short.message.endswith("30mm apart, under the 31mm margin"), short.message


@pytest.mark.parametrize("margin", [30 * mm, 30.00003 * mm])
def test_a_gap_within_the_bisections_error_of_its_margin_is_too_close_to_tell(margin):
    """Each event is found to within half the bisection's width (1e-6 of the range, 5e-5mm here): a gap of 30mm is
    not proved at least 30.00003mm (it passed, read as 30 >= 30.00003 - 1e-4), nor exactly 30mm."""
    [c] = run(("at 40", "at 70", {"margin": margin}))
    assert not c.passed and "too close to tell" in c.message and "within the bisection's error (5e-05mm an event)" \
        in c.message, c.message


def test_a_strict_order_is_proved_beyond_the_error_or_too_close_to_tell():
    """margin=0 is strictly before, beyond both events' errors: two events 3e-5mm apart (inside one bisection cell)
    are too close to tell, either way round (it said the second came first, though it may not have)."""
    class Close(Rig):
        def events(self):
            e = super().events()
            e["at 40+"] = mech.event("at 40+", self.slide, self.carriage, along="+x", reaches=40.00003 * mm)
            return e

    for a, b in (("at 40", "at 40+"), ("at 40+", "at 40")):
        [c] = build(type("C", (Close,), {"cases": ((a, b, {}),)})()).checks
        assert not c.passed and "too close to tell" in c.message and "comes first" not in c.message, c.message


def test_two_events_of_one_name_are_read_each_its_own():
    class Twins(Rig):
        def events(self):
            return {"a": mech.event("e", self.slide, self.carriage, along="+x", reaches=40 * mm),
                    "b": mech.event("e", self.slide, self.carriage, along="+x", reaches=70 * mm)}

    [c] = build(type("T", (Twins,), {"cases": (("a", "b", {}),)})()).checks
    assert c.passed and c.message == "e at carriage 40mm; e at carriage 70mm: 30mm apart", c.message


class Planes(Rig):
    """The rig with a post standing still at x 70 (its nose port's plane at x 75, normal +x): the carriage reaches
    that plane at 75mm; and its own nose's plane, which it carries, it never reaches."""

    def build(self):
        super().build()
        self.post = Block().at(70 * mm, 40 * mm, 0 * mm)

    def events(self):
        e = super().events()
        e["post"] = mech.event("post", self.slide, self.carriage, reaches=self.post.nose)
        e["own nose"] = mech.event("own nose", self.slide, self.carriage, reaches=self.carriage.nose)
        e["post back"] = mech.event("post back", self.slide, self.carriage.nose, along="+x", reaches=self.post.nose)
        return e


def test_an_event_reaches_a_ports_plane_read_where_the_state_puts_it():
    [post, own, back] = build(type("P", (Planes,), {"cases": (("at 70", "post", {}), ("at 40", "own nose", {}),
                                                              ("at 40", "post back", {}))})()).checks
    assert post.passed and "post at carriage 75mm" in post.message, post.message
    assert not own.passed and "own nose never happens" in own.message, own.message
    assert back.passed and "post back at carriage 70mm" in back.message, back.message


def test_the_wrong_order_and_a_missing_event_fail():
    [late, never] = run(("at 70", "at 40", {}), ("at 40", "never", {}))
    assert not late.passed and late.message.endswith(": at 40 comes first"), late.message
    assert not never.passed and "never never happens over carriage 0 to 100mm" in never.message, never.message


def test_an_event_reached_at_the_start_says_so():
    [c] = run(("already", "at 40", {}))
    assert c.passed and "already at carriage 0mm (already at the range's start)" in c.message, c.message


def test_a_swing_event_is_its_angle():
    [c] = run(("tip at 60", "tip at 120", {"margin": 59 * deg}))
    assert c.passed and float(c.measured.value) == pytest.approx(60.0, abs=1e-3), c.message
    assert "tip at 60 at bar 60deg; tip at 120 at bar 120deg" in c.message


def test_a_tied_motions_event_is_read_on_its_drivers_coordinate():
    [c] = run(("lift 30", "tip at 120", {}))
    assert c.passed and "lift 30 at bar 60deg" in c.message, c.message


def test_events_on_two_coordinates_are_refused():
    [c] = run(("at 40", "tip at 60", {}))
    assert not c.passed and c.code == "bad-check-args" and "compare along one free coordinate" in c.message


def test_a_margin_of_the_wrong_unit_is_refused():
    [c] = run(("at 40", "at 70", {"margin": 3 * deg}))
    assert not c.passed and "margin=: a length, as carriage is in mm" in c.message, c.message


@pytest.mark.parametrize("kw, words", [({"along": "up"}, "a direction"), ({"along": (0, 0, 0)}, "a direction"),
                                       ({"reaches": 3 * deg}, "reaches=: a length"),
                                       ({"along": None}, "along=: the direction the point reaches a length along")])
def test_event_refusals(kw, words):
    r = type("Rig", (Rig,), {})().record()
    args = {"along": "+x", "reaches": 1 * mm, **kw}
    with pytest.raises(ModelError, match=words):
        mech.event("e", r.slide, r.carriage, **args)
    with pytest.raises(ModelError, match="a part .* or a frame or datum port"):
        mech.event("e", r.slide, 3, along="+x", reaches=1 * mm)
    with pytest.raises(ModelError, match="a motion with a pose"):
        mech.event("e", r.carriage, r.carriage, along="+x", reaches=1 * mm)


def test_an_event_is_a_value():
    r = type("Rig", (Rig,), {})().record()
    e = mech.event("e", r.slide, r.carriage, along="-y", reaches=2 * mm)
    assert isinstance(e, Event) and e.along == (0.0, -1.0, 0.0) and e.reaches == 2.0
    assert e.coordinate.name == "carriage"


# --- the unused-port lint counts the ports motions, members and events read (fix batch 3) -----------------------------


SPRING = mech.CompressionSpring(1.9 * mm, 17 * mm, 6, 46 * mm)


class Seat(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.seat_at = Datum.frame(at=(0 * mm, 0 * mm, 5 * mm), normal="+z")
        self.spare_at = Datum.frame(at=(0 * mm, 0 * mm, -5 * mm), normal="-z")
        self.port("seat", self.seat_at)
        self.port("spare", self.spare_at)


class Read(Rig):
    """The rig with a spring from one seat's `seat` to the other's `spare` (a member reading both), an event reaching
    the post's nose (a check reading it) and the bar's swing about its pivot (a motion reading it): none of those
    ports is unused; the other two seat ports, and the bar's `tip`, which nothing here reads, still are."""

    def build(self):
        super().build()
        self.low = Seat().at(0 * mm, -200 * mm, 0 * mm)
        self.high = Seat().at(0 * mm, -200 * mm, 30 * mm)
        self.spring = mech.SpringBetween(SPRING, self.low.seat, self.high.spare)
        self.post = Block().at(70 * mm, 40 * mm, 0 * mm)

    def events(self):
        e = super().events()
        e["post"] = mech.event("post", self.slide, self.carriage, reaches=self.post.nose)
        return e


def test_ports_a_motion_a_member_or_an_event_reads_are_used():
    found = build(type("R", (Read,), {"cases": (("at 70", "post", {}),)})())
    unused = {str(next(iter(d.flags))) for d in found.diagnostics if d.code == "unused-port"}
    assert "r.bar.pivot" not in unused and "r.post.nose" not in unused, unused  # a swing's axis, an event's plane
    assert "r.low.seat" not in unused and "r.high.spare" not in unused, unused  # a spring's ends
    assert {"r.low.spare", "r.high.seat", "r.bar.tip"} <= unused, unused


def test_a_port_a_sub_assembly_forwards_moves_with_the_part_that_declares_it():
    """#206: the port's owner is the sub-assembly it is forwarded on, which stands still while its block slides."""

    class Carriage(Assembly):
        def build(self):
            self.block = Block()
            self.port("nose", self.block.nose)

    class Forwarded(Assembly):
        def build(self):
            self.sub = Carriage().at(20 * mm, 0 * mm, 0 * mm)
            self.target = Block().at(40 * mm, 0 * mm, 0 * mm)
            self.slide = mech.Slide(self.sub.block, along="+x", range=(0 * mm, 100 * mm), at=20 * mm)

        def checks(self):
            for nose in (self.sub.block.nose, self.sub.nose):
                yield mech.before_ok(
                    mech.event("point", self.slide, nose, along="+x", reaches=45 * mm),
                    mech.event("plane", self.slide, self.target, reaches=nose), name="reads")

    direct, forwarded = build(Forwarded()).checks
    assert "point at sub.block 40mm" in direct.message and "never" not in direct.message, direct.message
    assert forwarded.message == direct.message
