"""belt_ok's frame rule (E1 Task 8, spec §3, §9.2): the belt's tension alone on the frame that closes its loop, both
bounds; the slack the frame's give takes up against the tensioner's take-up, and the tension it can reach."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Datum, Holes, Part, build, deg, hole, joint, mm, xyz
from aicad.kits import mech
from aicad.kits.mech.belt_checks import RULES
from aicad.project import build_file

ROOT = Path(__file__).parents[1] / "fixtures" / "plotter_probe"


def _frame(cls):
    result = build_file(f"{ROOT / 'parts' / 'frames.py'}:{cls}", root=str(ROOT))
    [c] = [c for c in result.checks if c.name.endswith("frame")]
    return c


def test_the_rule_is_listed():
    assert RULES[-1] == "frame" and len(RULES) == 11


@pytest.fixture(scope="module")
def beltx():
    return _frame("BeltX")


def test_the_probes_frame_lets_the_tensioner_reach_only_a_few_newtons(beltx):
    c = beltx
    assert not c.passed and "the tensioner's range takes up only 24mm, so it reaches only" in c.message
    reached = float(c.message.split("reaches only ")[1].split("N a span")[0])
    assert 2.0 < reached < 10.0 and "not 44.5N" in c.message  # the research: near 10N (its 54mm closing); 5N here
    assert "the rods bearing on both towers" in c.message
    assert any(i.name == "take-up" and i.value.value == pytest.approx(24.0) for i in c.inputs)


def test_the_tension_it_reaches_is_said_to_be_a_linear_estimate_from_both_bounds(beltx):
    # E1 Fix C1 (the Task 8 review's I1): the figure scales a slack solved where the frame folds; it is said to be an
    # estimate, the fold read in either bound, and at the tension reached the frame is back inside the linear range
    c = beltx
    assert "it folds, with its joints rigid and pinned" in c.message
    assert "N with its joints pinned)" in c.message
    assert "a linear estimate (the frame's give scaled to the tension, the belt's own stretch T·L/EA counted: at it" \
        in c.message and "inside small-deflection theory" in c.message
    slack = {i.name: i.value.value for i in c.inputs if i.name.startswith("slack")}
    assert slack["slack (rigid)"] == pytest.approx(205, rel=0.03) and slack["slack (pinned)"] == pytest.approx(
        329, rel=0.03)


def test_the_strutted_frame_keeps_its_tension():
    c = _frame("BeltStrut")
    assert c.passed and c.warns is None and "within the tensioner's 24mm take-up" in c.message
    assert "xrods[0]" in c.message and c.measured.value < 1.0  # the belt's slack, mm


def test_a_frame_it_cannot_model_passes_with_the_reason():
    from aicad import build
    from aicad.kits import mech
    from tests.mech.test_belt_motion import Axis

    class Loose(Axis):  # the pulley and the idler stand on nothing that joins them
        def checks(self):
            yield from mech.belt_ok(self.belt, slide=self.slide())

    [c] = [c for c in build(Loose()).checks if c.name.endswith("frame")]
    assert c.passed and c.message == ("the frame between its wraps is not checked: nothing joins pulley to idler: "
                                      "holds_ok(...) on the parts between them checks it")


# --- the rule's branches on a frame's readings as given (E1 Fix C1, the Task 8 review's I2 and minors) ------------


def _rule(monkeypatch, rigid, pinned, *, tensioner=True, given=24.0, length=600.0):
    """The frame rule on readings as given: `rigid`/`pinned` each `(slack, rotation)` or None (a mechanism)."""
    import aicad.kits.mech.kernel.belt_measured as bc
    import aicad.structure.kernel.structure_measured as ks
    from aicad.kits.mech import drive_data as dd

    def reading(bound, got):
        if got is None:
            return SimpleNamespace(bound=bound, sol=None, free="arm_l turns about its screws", slack=0.0, closing=0.0,
                                   rotation=0.0, found="")
        return SimpleNamespace(bound=bound, sol=object(), free="", slack=got[0], closing=got[0] / 2, rotation=got[1],
                               found="")

    monkeypatch.setattr(ks, "belt_frame", lambda *a: (["a", "b"], [reading("rigid", rigid),
                                                                   reading("pinned", pinned)], ""))
    monkeypatch.setattr(bc, "_range_lengths", lambda node, belt: (0.0, given))
    belt = SimpleNamespace(tension=None, spec=dd.GT2_6, tensioner=object() if tensioner else None, closed=True,
                           name="belt")
    return bc._frame(SimpleNamespace(length=length, ends=()), belt, None, None, (), None)


def test_a_rigid_mechanism_fails(monkeypatch):
    status, message, *_ = _rule(monkeypatch, None, None)
    assert status == "fail" and "is a mechanism under its" in message and "arm_l turns about its screws" in message


def test_only_pinned_joints_slacken_it_past_the_take_up(monkeypatch):
    status, message, warns, *_ = _rule(monkeypatch, (10.0, 0.01), (40.0, 0.02))
    assert status == "pass" and warns == "fixity-decides"
    assert "takes it up with its joints rigid, not pinned" in message and "a linear estimate" in message


def test_a_pinned_mechanism_is_named_not_zero_newtons(monkeypatch):
    status, message, warns, *_ = _rule(monkeypatch, (10.0, 0.01), None)
    assert warns == "fixity-decides" and "with its joints pinned the frame is a mechanism" in message
    assert "(0N)" not in message
    status, message, *_ = _rule(monkeypatch, (100.0, 0.01), None)
    assert status == "fail" and "(with its joints pinned the frame is a mechanism)" in message


def test_a_fold_with_its_joints_pinned_alone_is_said(monkeypatch):
    status, message, *_ = _rule(monkeypatch, (100.0, 0.05), (300.0, 0.5))
    assert status == "fail" and "it folds, with its joints pinned" in message


def test_with_no_tensioner_a_frame_that_slackens_the_belt_past_its_running_range_warns(monkeypatch):
    # the slack that moves its tension by Gates' minimum running tension, T_min·L/EA (the spans rule's limit), not a
    # literal 2mm, under the tensioner's own code, naming the fix
    from aicad.kits.mech import drive_data as dd

    most = dd.stroke_limit(dd.GT2_6, 600.0 * mm).value
    status, message, warns, *_ = _rule(monkeypatch, (2 * most, 0.0), (3 * most, 0.0), tensioner=False)
    assert status == "pass" and warns == "belt-tensioner"
    assert f"{most:.3g}mm" in message and "Gates' minimum running tension" in message
    assert "add a tensioner" in message and "stiffen the frame" in message
    status, message, warns, *_ = _rule(monkeypatch, (most / 2, 0.0), (most / 2, 0.0), tensioner=False)
    assert status == "pass" and warns is None and "no tensioner takes it up" in message


def test_a_declared_holds_on_a_part_with_no_data_is_not_modelled():
    # belt_frame sets its path up as measure_holds does: a part with no stiffness data is named, not passed to the
    # frame model (E1 Fix C1: an obscure "kernel failed to measure")
    from aicad import holds_ok
    from aicad.kits import mech
    from aicad.project import build_file

    result = build_file(f"{ROOT / 'parts' / 'frames.py'}:BeltX", root=str(ROOT))
    plotter = type(result.built.part)

    class Declared(plotter):
        def checks(self):
            yield holds_ok(self.xbridge, self.xmotor, self.arm_l, loads=self.xbelt)
            yield from mech.belt_ok(self.xbelt, slide=self.xslide())

    from aicad import build

    [c] = [c for c in build(Declared(), result.profile).checks if c.name.endswith("frame")]
    assert c.passed and "xmotor is" in c.message and "no stiffness or strength data" in c.message



def test_the_take_up_must_cover_the_frames_slack_and_the_belts_own_stretch(monkeypatch):
    # the final review's m4: the reach given / (slack/T + L/EA) and the fail test agree. 23mm of slack within 24mm of
    # take-up, but with the belt's own stretch (44.5N x 600mm / 16.9kN = 1.58mm) past it: it reaches under 44.5N
    status, message, *_ = _rule(monkeypatch, (23.0, 0.01), (23.5, 0.01))
    assert status == "fail" and "it reaches only" in message, message
    status, message, *_ = _rule(monkeypatch, (10.0, 0.01), (12.0, 0.01))
    assert status == "pass" and "the belt's own stretch" in message and "1.58mm" in message, message


# --- the tensioner's own pivot (#37) ------------------------------------------------------------------------------


class _Base(Part):
    """A printed bar: a pulley's seat on a pad at one end (x 0), an M3 insert under the tensioner's hub at x 100."""

    process, material = "fdm", "petg"

    def build(self):
        self.body = Box(140 * mm, 30 * mm, 10 * mm).at(50 * mm, 0 * mm, 0 * mm)
        self.ins = Holes(hole.insert(M3_HEATSET), at=[xyz(x=100 * mm, y=0 * mm)]).through(self.body.top)
        self.pad = Box(20 * mm, 20 * mm, 15 * mm)
        self.seat_at = Datum.frame(at=(0 * mm, 0 * mm, 15 * mm), normal="+z")
        self.port("seat", self.seat_at)


class _Hub(Part):
    """The tensioner's hub on its one M3, the pulley's seat 2mm off it."""

    process, material = "fdm", "petg"

    def build(self):
        self.body = Box(30 * mm, 30 * mm, 5 * mm)
        self.clear = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)
        self.seat_at = Datum.frame(at=(2 * mm, 0 * mm, 5 * mm), normal="+z")
        self.bolt_at = Datum.frame(normal="+z")
        self.port("seat", self.seat_at)
        self.port("bolt", self.bolt_at)


class _Pivoting(Assembly):
    def build(self):
        self.base = _Base()
        self.hub = _Hub().at(100 * mm, 0 * mm, 10 * mm)
        self.fixed = mech.Pulley(20)
        self.roller = mech.Pulley(20)
        joint(self.base.seat, self.fixed.bore)
        joint(self.hub.seat, self.roller.bore)
        self.turn = mech.Swing(self.roller, about=self.hub.bolt, range=(-90 * deg, 90 * deg), at=0 * deg,
                               carried=[self.hub])
        self.belt = mech.Belt([(self.fixed, "ccw"), (self.roller, "ccw")], closed=True, tensioner=self.turn)

    def checks(self):
        yield from mech.belt_ok(self.belt)


def test_a_tensioners_own_pivot_is_held_with_the_other_joints_pinned():
    """The hub turns about its one screw: that is the tensioner's motion, which its spring or lock holds, so it is no
    mechanism of the frame's (#37)."""
    [c] = [c for c in build(_Pivoting()).checks if c.name.endswith("frame")]
    assert c.passed and c.warns != "fixity-decides", c.message
    assert "mechanism" not in c.message and "hub" in c.message, c.message


def test_a_take_up_that_cannot_be_routed_fails_the_frame_rule_in_its_own_words(monkeypatch):
    """The frame rule reads the take-up over the tensioner's range, as the length and tensioner rules do: an end the
    belt cannot be routed at is that rule's verdict too, not a crash (#205)."""
    import aicad.kits.mech.kernel.belt_measured as bc

    def unroutable(node, belt):
        raise bc._Unroutable(-99.5, "the idler is on the pulley")

    monkeypatch.setattr(bc, "_range_lengths", unroutable)
    [c] = [c for c in build(_Pivoting()).checks if c.name.endswith("frame")]
    assert c.status == "fail" and c.code == "bad-belt" and "the belt can't be routed: " in c.message, c.message
