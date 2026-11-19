"""Fuzz the weld kit's butted tubes, springback and beads (plan rev 2 item 10): a random butted tube's material is
the closed form's (its outside less a bore of cylinders and frusta through its stations); a bend's springback is
positive, takes the die tighter than the bend and grows with yield over modulus; a random square tee's bead is the
closed form's region within g of both tubes. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Assembly, build, mm
from aicad.processes.tube import tube_rules as rules
from aicad.kernel.faces import solids_of, volume
from aicad.kits import weld
from aicad.profile import Profile
from tests.kernel.test_weld_beads import butted_volume, square_tee_bead

STEEL = Profile(process="none", material="steel_4130")
SLOW = max(4, settings.default.max_examples // 4)  # each example builds a part


@settings(max_examples=SLOW)
@given(od=st.floats(19.0, 35.0), tm=st.floats(0.4, 0.8), step0=st.floats(0.1, 0.5), step1=st.floats(0.0, 0.5),
       l0=st.floats(0.0, 150.0), l1=st.floats(0.0, 150.0), taper=st.floats(10.0, 60.0), length=st.floats(300.0, 600.0))
def test_a_butted_tubes_material_is_the_closed_forms(od, tm, step0, step1, l0, l1, taper, length):
    l0 = l0 if l0 > 5 else 0.0
    l1 = l1 if l1 > 5 and step1 > 0.05 else 0.0
    if not (l0 or l1):
        l0 = 50.0
    t0, t1 = tm + step0, tm + max(step1, 0.1)
    r = od / 2

    class One(Assembly):
        def build(self):
            self.t = weld.tube((0 * mm, 0 * mm, 0 * mm), (length * mm, 0 * mm, 0 * mm), od=od * mm, wall=t0 * mm,
                               butt=weld.Butt(tm * mm, length=(l0 * mm, l1 * mm), taper=taper * mm,
                                              ends=(t0 * mm, t1 * mm)))

    res = build(One(), STEEL)
    assert not [d for d in res.diagnostics if d.level == "error"], [d.message for d in res.diagnostics]
    shape = res.built.children["t"].local_body.shape
    a, b = (t0 if l0 else tm), (t1 if l1 else tm)
    stations = [(0, a)] + ([(l0, t0), (l0 + taper, tm)] if l0 else []) + (
        [(length - l1 - taper, tm), (length - l1, t1)] if l1 else []) + [(length, b)]
    want = butted_volume(r, stations)
    assert len(solids_of(shape)) == 1
    assert volume(shape) == pytest.approx(want, rel=1e-6)


@given(od=st.floats(10.0, 60.0), frac=st.floats(0.02, 0.2), d=st.floats(1.0, 20.0), angle=st.floats(1.0, 170.0),
       e=st.floats(50000.0, 220000.0), sy=st.floats(100.0, 1200.0), more=st.floats(1.01, 3.0))
def test_springback_is_positive_and_grows_with_yield_over_modulus(od, frac, d, angle, e, sy, more):
    wall, radius = frac * od, d * od
    try:
        s = rules.springback(od, wall, radius, angle, e, sy)
    except ValueError:
        assert (od / 2) / radius <= sy / e  # it only refuses a bend that never yields
        return
    assert s["opens"] > 0 and s["overbend"] > 0 and s["die"] < radius and s["bend_to"] > angle
    assert s["bend_to"] * s["die"] == pytest.approx(angle * radius)  # the arc the die bends is the one kept
    harder = rules.springback(od, wall, radius, angle, e, sy * more)
    stiffer = rules.springback(od, wall, radius, angle, e * more, sy)
    assert harder["opens"] > s["opens"] > stiffer["opens"]
    assert harder["die"] < s["die"] < stiffer["die"]


@settings(max_examples=SLOW)
@given(beta=st.floats(0.25, 0.6), leg=st.floats(0.8, 3.0), run_r=st.floats(12.0, 22.0))
def test_a_square_tees_bead_is_the_closed_forms(beta, leg, run_r):
    class Tee(Assembly):
        def build(self):
            self.run = weld.tube((-150 * mm, 0 * mm, 0 * mm), (150 * mm, 0 * mm, 0 * mm), od=2 * run_r * mm,
                                 wall=1.2 * mm)
            self.branch = weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, 200 * mm), od=2 * run_r * beta * mm,
                                    wall=0.9 * mm)
            self.j = weld.cope(self.branch, onto=self.run, leg=leg * mm)

    res = build(Tee(), STEEL)
    assert not [d for d in res.diagnostics if d.level in ("error", "warning")], [d.message for d in res.diagnostics]
    bead = res.built.children["j_bead_run"].local_body.shape
    assert len(solids_of(bead)) == 1
    assert volume(bead) == pytest.approx(square_tee_bead(run_r, run_r * beta, leg / math.sqrt(2)), rel=0.01)
