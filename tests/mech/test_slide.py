"""mech.Slide (D1 Task 7, spec §4): a carriage swept over its range by turns(self, slide), carried parts with it,
rides left out; Slide.to for reach; the refusals."""
import pytest

from aicad import Assembly, build, mm
from aicad.checks import Moved, Shift
from aicad.kits import mech
from tests.mech.test_lead_screw import Stand


class Glide(Stand):
    def checks(self):
        yield mech.turns(self, self.slide())

    def slide(self, hi=60 * mm):
        return mech.Slide(self.carriage, along="+z", range=(0 * mm, hi), carried=[self.bearings, self.nut],
                          rides=[self.rods, self.screw])


def test_a_slide_over_its_range_passes_and_too_far_fails():
    [ok] = build(Glide()).checks
    assert ok.status == "pass" and "carriage at 0mm to carriage at 60mm" in ok.message, ok.message
    far = type("F", (Glide,), {"checks": lambda self: iter([mech.turns(self, self.slide(100 * mm))])})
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
            yield mech.turns(self, mech.Train([(lead, self.screw, self.slide())]), over=60 * mm)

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
        yield mech.turns(self, self.slide(), steps=2)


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
