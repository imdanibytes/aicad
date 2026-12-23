"""mech.Slide (D1 Task 7, spec §4): a carriage swept over its range by turns(self, slide), carried parts with it,
rides left out; Slide.to for reach; the refusals."""
import pytest

from aicad import Assembly, build, mm
from aicad.checks import Moved, Shift
from aicad.kits import mech
from tests.mech.test_lead_screw import Stand
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep


class Glide(Stand):
    def checks(self):
        yield mech.turns_ok(self, self.slide())

    def slide(self, hi=60 * mm):
        return mech.Slide(self.carriage, along="+z", range=(0 * mm, hi), carried=[self.bearings, self.nut],
                          rides=[self.rods, self.screw])


def test_a_slide_over_its_range_passes_and_too_far_fails():
    [ok] = build(Glide()).checks
    assert ok.status == "pass" and "carriage at 0mm to carriage at 60mm" in ok.message, ok.message
    far = type("F", (Glide,), {"checks": lambda self: iter([mech.turns_ok(self, self.slide(100 * mm))])})
    [bad] = build(far()).checks
    assert bad.status == "fail" and "carriage at" in bad.message and "top" in bad.message, bad.message


def test_slide_to_is_a_moved_shift():
    s = Glide().record()
    moved = s.slide().to(30 * mm)
    assert isinstance(moved, Moved) and moved.label == "carriage at 30mm"
    assert all(m == Shift((0.0, 0.0, 30.0)) for _, m in moved.moves)
    assert s.carriage in [u for u, _ in moved.moves] and s.bearings[0] in [u for u, _ in moved.moves]


def test_a_slide_driven_by_a_lead_screw():
    """Spec §4: a Slide is a lead-screw link's b: the screw drives the carriage along the slide."""
    class Driven(Glide):
        def checks(self):
            lead = mech.LeadScrewPair(self.screw, self.nut)
            yield mech.turns_ok(self, mech.Train([(lead, self.screw, self.slide())]), over=60 * mm)

    [check] = build(Driven()).checks
    assert check.status == "pass" and "(carriage +60mm)" in check.message, check.message


@pytest.mark.parametrize("kwargs, words", [
    (dict(along="up"), "along is '+x'"),
    (dict(range=(10 * mm, 0 * mm)), "range is (low, high)"),
    (dict(at=80 * mm), "at 80mm lies outside"),
])
def test_slide_refusals(kwargs, words):
    from aicad.kits.mech import GearError

    s = Glide().record()
    args = dict(along="+z", range=(0 * mm, 60 * mm)) | kwargs
    with pytest.raises(GearError) as exc:
        mech.Slide(s.carriage, **args)
    assert words in exc.value.message, exc.value.message


class Stopped(Glide):
    """The glide with the tab in the carriage's way between its 0 and 30mm samples (steps=2)."""

    tab = True

    def checks(self):
        yield mech.turns_ok(self, self.slide(), steps=2)


@pytest.mark.parametrize("stage, status", [(Glide, "pass"), (Stopped, "fail")])
def test_a_slide_in_a_turned_assembly_moves_in_its_own_axes(stage, status):
    """The slide's direction is the checking assembly's +z, here the world's +x: the samples and the bisection
    between them move the carriage there (in its frame, not the world's), into the tab and past it."""
    from aicad import Datum

    class Turned(Assembly):
        def build(self):
            self.side = Datum.frame(normal="+x")
            self.stage = stage().on(self.side)

    [check] = build(Turned()).checks
    assert check.status == status, check.message
    if status == "fail":
        assert "stage.stop" in check.message and "carriage at" in check.message, check.message


def test_slide_positions_outside_the_range_are_refused():
    """Fix round 1 (review Minor 3): Slide.to and turns(self, slide, over=) keep to the range, as at= does."""
    from aicad.core.graph import ModelError
    from aicad.kits.mech import GearError

    s = Glide().record()
    with pytest.raises(GearError) as exc:
        s.slide().to(80 * mm)
    assert "80mm lies outside its range 0 to 60mm" in exc.value.message, exc.value.message
    with pytest.raises(ModelError) as exc:
        mech.turns_ok(s, s.slide(), over=80 * mm)
    assert "outside its range 0 to 60mm" in exc.value.message, exc.value.message


class Pushed(Glide):
    """The carriage on a slide driven by the lead screw, over=None: the slide's remaining range."""

    def checks(self):
        lead = mech.LeadScrewPair(self.screw, self.nut)
        yield mech.turns_ok(self, mech.Train([(lead, self.screw, self.slide())]), over=self.push)

    push = None


def test_a_lead_screw_slide_sweeps_its_range_and_refuses_to_leave_it():
    """Fix round 1 (review Minor 2): a Slide as a lead link's b: over defaults to the rest of its range, and an
    over past its range is refused, naming it."""
    [check] = build(Pushed()).checks
    assert check.status == "pass" and "(carriage +60mm)" in check.message, check.message
    from aicad.core.graph import ModelError

    s = Pushed().record()
    train = mech.Train([(mech.LeadScrewPair(s.screw, s.nut), s.screw, s.slide())])
    with pytest.raises(ModelError) as exc:
        mech.turns_ok(s, train, over=80 * mm)
    assert "outside its range 0 to 60mm" in exc.value.message, exc.value.message


def test_the_train_poses_a_slide_member_along_the_slide():
    """Fix round 1 (review Minor 2): poses moves a Slide member along the slide's direction, not the screw's."""
    s = Glide().record()
    slide = mech.Slide(s.carriage, along="+x", range=(0 * mm, 60 * mm))
    train = mech.Train([(mech.LeadScrewPair(s.screw, s.nut), s.screw, slide)])
    a = train.input_for(s.carriage, 10 * mm)
    pose = train.poses(a)[s.carriage]
    assert (pose.u.value, pose.v.value, pose.n.value) == pytest.approx((10, 0, 0))
    assert train.input_at(s.carriage, 10 * mm).value == pytest.approx(a.value)


def test_a_part_left_off_carried_names_carried():
    """After-probe P2: a Slide moves only its part and `carried=`; the nut under the carriage left out stays put, and
    the stroke's failure says so and how to carry it."""
    class Left(Glide):
        def checks(self):
            yield mech.turns_ok(self, mech.Slide(self.carriage, along="+z", range=(0 * mm, 60 * mm),
                                              carried=[self.bearings], rides=[self.rods, self.screw]))

    [check] = build(Left()).checks
    assert check.status == "fail" and "left.carriage and left.nut touch or overlap" in check.message, check.message
    assert "nut does not move at carriage at 0mm; if it rides on carriage, list it in carried=" in check.message, \
        check.message


def test_a_part_with_a_motion_of_its_own_is_not_told_to_be_carried():
    """#11: the nut has a slide of its own, which this stroke leaves where it is built: it is no passenger of the
    carriage, so the failure says to sweep the two together or tie them."""
    class Timed(Glide):
        def build(self):
            super().build()
            self.feed = mech.Slide(self.nut, along="+z", range=(0 * mm, 60 * mm))

        def checks(self):
            yield mech.turns_ok(self, mech.Slide(self.carriage, along="+z", range=(0 * mm, 60 * mm),
                                              carried=[self.bearings], rides=[self.rods, self.screw]))

    [check] = build(Timed()).checks
    assert check.status == "fail" and "timed.carriage and timed.nut touch or overlap" in check.message, check.message
    assert "nut does not move at carriage at 0mm, and has a motion of its own: sweep the two motions together" in \
        check.message, check.message
    assert "carried=" not in check.message and "rides=" not in check.message, check.message


def test_a_genuine_obstacle_names_no_carried_hint():
    """After-probe P2: a stop the carriage runs into, apart from it where it is built, is not one it carries."""
    [check] = build(Stopped()).checks
    assert check.status == "fail" and "does not move" not in check.message, check.message
