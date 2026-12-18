"""The tied sweep (one motion state, W2 spec §2.3): a motion tied to others is swept with its whole family, however it
is named, one continuous line along the free coordinate moving every kind at its tie's ratio and phase; its bound
`planar` where every body turns in one plane, else `RigidSweep.turning`, each body about its own axis; a clash a
frozen family would miss is found; the pass names the ties once."""
import math

import pytest

from aicad import build, mm
from aicad.kits import mech
from aicad.kits.mech.kinds import LinkageKind, SwingKind
from aicad.kits.mech.sweep_build import build as one_kind
from aicad.mechanism import Mech
from tests.mech import cam_rig as R
from tests.mech import tied_rig as T
from tests.mech.test_e1_turns_golden import fingerprint
from tests.mech.test_linkage import FourBar


def _turns(rig, **kw):
    """The rig's own turns check, built at the heavy level (the certified sweep)."""
    (sweep,) = build(rig, level="heavy", only=["turns"], **kw).checks
    return sweep


def _declared(rig, what, **kw):
    """`turns_ok(rig, what)`'s declaration, from one line (its source is the same for every call shape)."""
    return mech.turns_ok(rig, what, **kw)


# --- a slide tied to a swing: turning ---------------------------------------------------------------------------------

def test_a_slide_tied_to_a_swing_is_swept_with_it():
    sweep = _turns(T.SlideOnSwing())
    assert sweep.name == "turns(arm)" and sweep.passed, sweep.message
    assert sweep.message.endswith("; with block at 0.444444x + 0mm")  # the tie named once
    rig = T.SlideOnSwing().record()
    decl = _declared(rig, rig.swing)
    assert decl.turning is not None and decl.planar is None and decl.swing is None
    arm, block = decl.turning[:2]
    assert arm[1] is not None and arm[2] == pytest.approx(math.pi / 2) and arm[3] == 0.0  # 90deg about the post
    assert block[1] is None and block[2] == 0.0 and block[3] == pytest.approx(40.0)  # 40mm along +x


def test_the_clash_a_frozen_slide_would_miss_is_found_between_the_steps():
    """The block meets the wall at 25mm of slide, the swing at 56.25deg (between its 54 and 63deg steps); the swing's
    own sweep (its family left out, the block frozen as built) passes."""
    class Near(T.SlideOnSwing):
        wall_x = 130.0

    sweep = _turns(Near())
    assert not sweep.passed and "block" in sweep.message and "wall" in sweep.message, sweep.message
    at = float(sweep.message.split("arm at ", 1)[1].split("deg", 1)[0])
    assert at == pytest.approx(56.25, abs=0.3)

    class Frozen(Near):
        def checks(self):
            yield one_kind(self, (SwingKind(self.swing),), name="turns(frozen)")

    frozen = _turns(Frozen())
    assert frozen.passed, frozen.message


def test_a_turn_through_a_part_between_two_samples_is_found():
    """One step (both ends only, each clear): the arm passes through a pin at 45deg, which only the bisection between
    the ends reads, bound by the arm's `turning` rate."""
    class Pinned(T.SlideOnSwing):
        pin = True

        def checks(self):
            yield mech.turns_ok(self, self.swing, steps=1)

    sweep = _turns(Pinned())
    assert not sweep.passed and "stud" in sweep.message and "arm" in sweep.message, sweep.message
    at = float(sweep.message.split("arm at ", 1)[1].split("deg", 1)[0])
    assert 30.0 < at < 45.0


def test_a_member_alone_is_its_roots_sweep():
    rig = T.SlideOnSwing().record()
    root = fingerprint(_declared(rig, rig.swing))
    assert fingerprint(_declared(rig, rig.slide)) == root
    assert fingerprint(_declared(rig, [rig.slide, rig.swing])) == root


# --- cam drives tied to a crank ----------------------------------------------------------------------------------------

def test_a_cam_square_to_the_crank_is_swept_with_it():
    """W2: a cam's axis need not lie along its crank's normal (the old timed drive's refusal): the line's bodies turn
    about two normals, so the bound is `turning`, each about its own axis."""
    rig = T.CamAcross().record()
    decl = _declared(rig, rig.cams)
    assert decl.name == "turns(cycle)" and decl.turning is not None and decl.planar is None
    assert _declared(rig, rig.cycle).turning == decl.turning
    sweep = _turns(T.CamAcross())
    assert sweep.passed, sweep.message
    assert sweep.message.endswith("; with cams at 0.5x + 90deg")


def test_a_valve_square_to_the_crank_meets_its_stop_where_the_lift_reaches_it():
    class Low(T.CamAcross):
        stop_z = -45.0  # the disc reaches z -48 at full lift: it meets the stop past 5mm of lift

    sweep = _turns(Low())
    assert not sweep.passed and "valve" in sweep.message and "stop" in sweep.message, sweep.message
    c = float(sweep.message.split("cycle at ", 1)[1].split("deg", 1)[0])
    rig = Low().record()
    lift = rig.cams.lift(0, rig.cams.tie.value(c))
    assert lift == pytest.approx(5.0, abs=0.05)  # the disc at z -40 less the lift: the stop's top at -45


def test_two_cams_tied_at_two_ratios_sweep_as_one():
    class Fast(R.Pair):
        exhaust_ratio = 1.0  # the exhaust cam turns with the crank, the intake at half

    rig = Fast().record()
    decl = _declared(rig, rig.intake_cams)
    assert decl.name == "turns(cycle)" and decl.planar is not None and decl.planar[4:] == ()  # layered: one plane
    rates = {entry[0]: entry[1] for entry in decl.planar[3]}
    assert rates[(rig.exhaust_cam,)] == pytest.approx(2 * rates[(rig.intake_cam,)])  # twice the turn over the line
    assert (rig.exhaust_cams.lo, rig.exhaust_cams.hi) == (-90.0, 630.0)
    sweep = _turns(Fast())
    assert sweep.passed, sweep.message
    assert "intake cams at 0.5x + 90deg, exhaust cams at 1x + -90deg" in sweep.message


def test_every_call_shape_of_a_cam_family_is_one_declaration():
    rig = R.Pair().record()
    root = fingerprint(_declared(rig, rig.cycle))
    for what in (rig.intake_cams, rig.exhaust_cams, [rig.exhaust_cams, rig.cycle, rig.intake_cams]):
        assert fingerprint(_declared(rig, what)) == root


def test_the_engine_like_family_keeps_its_planar_bound():
    """Every cam along the crank's normal: the line keeps `planar` (and its layered proof), each cam's turn about its
    own axis read about the crank's with its offset in its shift, as the old timed drive's was."""
    rig = R.Pair().record()
    decl = _declared(rig, rig.cycle)
    assert decl.planar is not None and decl.turning is None and decl.planar[4:] == ()
    entries = {entry[0]: entry for entry in decl.planar[3]}
    off = math.dist((0, 0, R.AXIS_Z), (0, 0, -135))  # the cam's axis from the crank's, square to +x
    shaft = entries[(rig.intake_cam,)]
    assert shaft[1] == pytest.approx(math.radians(360)) and shaft[2] == pytest.approx(math.radians(360) * off)


def test_a_list_with_a_tied_and_a_free_motion_is_mixed():
    """A family and another free coordinate (a slide carrying nothing of it): `mixed`'s lines, each along a free
    coordinate moving its whole family; the lead names the ties once."""
    class WithSlide(T.SlideOnSwing):
        def checks(self):
            yield mech.turns_ok(self, [self.swing, mech.Slide(self.wall, "+x", (0 * mm, 10 * mm))])

    sweep = _turns(WithSlide())
    assert sweep.name == "turns(arm, wall)" and sweep.passed, sweep.message
    assert "lines; with block at 0.444444x + 0mm)" in sweep.message


def test_untied_motions_sweep_as_before():
    """No tie: a linkage alone is still its own `build` sweep, named as before, nothing tied (the goldens hold the
    rest); a tied one's mechanism closes over its family."""
    four = FourBar().record()
    decl = _declared(four, four.lk)
    assert decl.tied == "" and decl.turning is None and decl.name == "turns(crank)"
    rig = R.Timed().record()
    assert Mech(rig, [LinkageKind(rig.cycle)]).ties_text() == "with cams at 0.5x + 90deg"
