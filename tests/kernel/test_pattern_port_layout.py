"""A hole-pattern port's u and v come from the pattern's layout frame, never
from an instance's own turned face (M2 decision, 2026-09-29; spec §3.6):
the `.on()` target of the patterned feature the holes are drilled in (the
first target's frame for a target pattern, followed back through a target
that is itself an instance's end), that face with `face=`, or the one face
a `Holes` is drilled on. n and the centre are the drilled plane's. So a
turn on symmetric standoffs, or a polar pattern's per-instance turns, never
turns a jointed board."""
import math

import pytest

from aicad import Angle, Assembly, Box, Cylinder, Extrude, Holes, Part, Shell, Sketch, deg, joint, mm, polar
from aicad.errors import AicadError
from aicad.kernel.evaluate import evaluate, port_frame

TOL = 1e-6


def corners(dx, dy):
    return [(u, v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


class Case(Part):
    spin: Angle = 0 * deg
    nested = False  # bosses .on(standoffs.top), drilled instead of the standoffs

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.cav = Shell(self.body.top, 2 * mm)
        floor = self.cav.inner(self.body.bottom)
        self.st = Cylinder(3.5 * mm, 6 * mm).on(floor, turn=self.spin).at_each(corners(43 * mm, 23 * mm))
        drilled = self.st
        if self.nested:
            self.boss = Cylinder(2.5 * mm, 1 * mm).on(self.st.top, turn=self.spin)
            drilled = self.boss
        self.ins = Holes(3 * mm, 4 * mm).through(drilled.top)
        self.port("board", self.ins)


class Board(Part):
    def build(self):
        self.pcb = Box(50 * mm, 30 * mm, 1.6 * mm)
        self.usb = Box(8 * mm, 6 * mm, 3 * mm).on(self.pcb.top, offset=(20 * mm, 0 * mm))
        self.h = Holes(3 * mm, at=corners(43 * mm, 23 * mm)).through(self.pcb.top)
        self.port("m", self.h, face=self.pcb.bottom)


def rect(spin, nested=False):
    class A(Assembly):
        def build(self):
            self.case = type("C", (Case,), {"nested": nested})(spin=spin)
            self.board = Board()
            joint(self.case.board, self.board.m, turn=0 * deg)

    return A()


def usb_centre(a):
    built = evaluate(a)
    return built.frame_of(a.board.usb.top).origin


@pytest.mark.parametrize("nested", [False, True])
def test_a_turn_on_symmetric_standoffs_never_moves_the_board(nested):
    want = usb_centre(rect(0 * deg, nested))
    assert want[0] == pytest.approx(20, abs=TOL) and want[1] == pytest.approx(0, abs=TOL)
    for spin in (90 * deg, 180 * deg, 37 * deg):
        assert usb_centre(rect(spin, nested)) == pytest.approx(want, abs=TOL), spin


def test_the_port_takes_u_and_v_from_the_on_target_not_instance_0():
    a = rect(180 * deg)
    built = evaluate(a)
    frame = port_frame(built, a.case.board)
    assert frame.u == pytest.approx((1, 0, 0), abs=TOL) and frame.v == pytest.approx((0, 1, 0), abs=TOL)
    assert frame.n == pytest.approx((0, 0, 1), abs=TOL)
    assert frame.origin == pytest.approx((0, 0, 8), abs=TOL)  # the centre is unchanged
    # instance 0's own top is turned half a turn
    assert built.frame_of(a.case.st[0].top).u == pytest.approx((-1, 0, 0), abs=TOL)


class Tri(Part):
    def build(self):
        self.body = Box(60 * mm, 60 * mm, 20 * mm)
        self.cav = Shell(self.body.top, 2 * mm)
        floor = self.cav.inner(self.body.bottom)
        self.st = Cylinder(3 * mm, 5 * mm).on(floor, offset=(4 * mm, 2 * mm), turn=20 * deg).at_each(
            polar(3, 15 * mm, start=7 * deg))
        self.ins = Holes(2 * mm, 4 * mm, at=[(0 * mm, 0 * mm)]).through(self.st.top)
        self.port("board", self.ins)


class TriBoard(Part):
    def build(self):
        self.pcb = Box(50 * mm, 50 * mm, 2 * mm)
        pts = [(15 * math.cos(math.radians(7 + 120 * i)) * mm, 15 * math.sin(math.radians(7 + 120 * i)) * mm)
               for i in range(3)]
        self.h = Holes(2 * mm, at=pts).through(self.pcb.top)
        self.port("m", self.h, face=self.pcb.bottom)


def test_a_polar_pattern_joins_at_0_120_and_240():
    class A(Assembly):
        def build(self):
            self.case = Tri()
            self.board = TriBoard()
            joint(self.case.board, self.board.m)

    with pytest.raises(AicadError) as info:
        evaluate(A())
    err = info.value
    assert err.code == "ambiguous-joint"
    assert err.message == "case.board and board.m join at turn=0deg, turn=120deg or turn=240deg; say which"


class Pockets(Part):
    """Blind pockets cut in a turned pattern, drilled through their floors
    (a cut's `end`)."""

    spin: Angle = 0 * deg

    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 10 * mm)
        self.pk = Extrude(Sketch.rect(8 * mm, 8 * mm).on(self.plate.top, turn=self.spin).at_each(
            corners(40 * mm, 20 * mm)), 3 * mm, cut=True)
        self.h = Holes(2 * mm).through(self.pk.end)
        self.port("p", self.h)


def test_a_cut_patterns_floor_takes_the_on_targets_axes():
    for spin in (0 * deg, 90 * deg, 180 * deg):
        p = Pockets(spin=spin)
        frame = port_frame(evaluate(p), p.p)
        assert frame.u == pytest.approx((1, 0, 0), abs=TOL), spin
        assert frame.v == pytest.approx((0, 1, 0), abs=TOL), spin
        assert frame.n == pytest.approx((0, 0, 1), abs=TOL), spin


def test_holes_on_a_list_of_unrelated_faces_take_the_first_faces_frame():
    class Two(Part):
        def build(self):
            self.body = Box(60 * mm, 40 * mm, 5 * mm)
            self.a = Cylinder(3 * mm, 4 * mm).on(self.body.top, offset=(-15 * mm, 0 * mm), turn=90 * deg)
            self.b = Cylinder(3 * mm, 4 * mm).on(self.body.top, offset=(15 * mm, 0 * mm))
            self.h = Holes(2 * mm, 2 * mm).through([self.a.top, self.b.top])
            self.port("p", self.h)

    p = Two()
    built = evaluate(p)
    frame = port_frame(built, p.p)
    assert frame.u == pytest.approx(built.frame_of(p.a.top).u, abs=TOL)
    assert frame.u == pytest.approx((0, 1, 0), abs=TOL)  # a's top, turned a quarter turn
