"""Freeform round two (2026-10-28): variable-radius fillets, G2 rims that end on a face, G2 corners.

Expected values come from the shapes' own sizes: a quarter-round's cross-section (1 - pi/4)·r², a box's corner."""
import math

import pytest

from aicad import Extrude, Fillet, Part, Sketch, build, mm, smooth
from aicad.errors import AicadError
from aicad.kernel.faces import is_valid, volume
from aicad.profile import Profile

BOX = 40.0, 20.0, 20.0


def _built(part):
    return build(part, Profile(process="none"))


def _errors(result):
    return [d for d in result.diagnostics if d.level == "error"]


class Edge(Part):
    """A box with its top front edge (along x) rounded."""

    r = 4 * mm

    def build(self):
        self.body = Extrude(Sketch.rect(BOX[0] * mm, BOX[1] * mm), BOX[2] * mm)
        self.round = Fillet(self.r, edges_between=(self.body.end, self.body.side["-v"]))


def _removed(part) -> float:
    result = _built(part)
    assert not _errors(result), [d.message for d in _errors(result)]
    return math.prod(BOX) - volume(result.built.body.shape)


def test_a_linear_radius_removes_the_mean_of_its_squares():
    part = Edge()
    part.r = (2 * mm, 6 * mm)
    removed = _removed(part)
    # (1 - pi/4) · L · (r0² + r0·r1 + r1²) / 3, the frustum of quarter-rounds; OCCT's law runs on the spine's
    # parameter, 2% off arc length
    assert removed == pytest.approx((1 - math.pi / 4) * BOX[0] * (4 + 12 + 36) / 3, rel=0.03)


def test_a_radius_law_through_points_sits_between_its_radii():
    part = Edge()
    part.r = [(0, 2 * mm), (0.5, 5 * mm), (1, 2 * mm)]
    removed = _removed(part)
    k = (1 - math.pi / 4) * BOX[0]
    assert k * 4 < removed < k * 25
    assert part.round.r == 2


def test_a_constant_law_is_one_radius():
    part = Edge()
    part.r = (3 * mm, 3 * mm)
    assert _removed(part) == pytest.approx((1 - math.pi / 4) * BOX[0] * 9, rel=1e-3)


@pytest.mark.parametrize("r, words", [
    ((2 * mm,), "Fillet r is a radius"),
    ([(0, 2 * mm), (0.7, 3 * mm), (0.5, 2 * mm), (1, 2 * mm)], "rise from 0 to 1"),
    ([(0.1, 2 * mm), (1, 3 * mm)], "rise from 0 to 1"),
    ([(0, 2 * mm), (2, 3 * mm)], "from 0 to 1"),
    ((2 * mm, -1 * mm), "must be > 0"),
])
def test_a_bad_radius_law_is_refused(r, words):
    with pytest.raises(AicadError, match=words):
        Fillet(r, edges_of=None, edges_between=(None, None))


class OpenG2(Part):
    """A box's top front edge rounded G2: the round ends on the box's two flat ends."""

    r = 4 * mm

    def build(self):
        self.body = Extrude(Sketch.rect(BOX[0] * mm, BOX[1] * mm), BOX[2] * mm)
        self.round = Fillet(self.r, edges_between=(self.body.end, self.body.side["-v"]), continuity="G2")

    def checks(self):
        yield smooth(self.body.end, self.round.faces, "G2")
        yield smooth(self.body.side["-v"], self.round.faces, "G2")


def test_a_g2_round_ends_on_flat_faces_curvature_continuous():
    result = _built(OpenG2())
    assert not _errors(result), [d.message for d in _errors(result)]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]
    shape = result.built.body.shape
    assert is_valid(shape)
    # fuller than the rolling ball: it removes less than (1 - pi/4)·r²·L, more than nothing
    removed = math.prod(BOX) - volume(shape)
    assert 0 < removed < (1 - math.pi / 4) * 16 * BOX[0]


def test_a_variable_g2_round():
    part = OpenG2()
    part.r = (2 * mm, 5 * mm)
    result = _built(part)
    assert not _errors(result), [d.message for d in _errors(result)]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]


class Soap(Part):
    """Every edge of a box rounded G2: eight corners where three rounds meet."""

    def build(self):
        self.body = Extrude(Sketch.rect(BOX[0] * mm, BOX[1] * mm), BOX[2] * mm)
        self.round = Fillet(4 * mm, edges_of=self.body.side, continuity="G2")

    def checks(self):
        yield smooth(self.body.end, self.round.faces, "G2")
        yield smooth(self.body.side, self.round.faces, "G2")


def test_g2_rounds_meeting_at_a_corner_get_a_tangent_patch_and_its_jump_is_reported():
    result = _built(Soap())
    assert not _errors(result), [d.message for d in _errors(result)]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]
    [note] = [d for d in result.diagnostics if d.code == "blend-corner"]
    assert note.level == "warning" and "8 corner patches" in note.message and "OCCT-470" in note.message
    jump = float(note.message.split("jumps up to ")[1].split("/mm")[0])
    assert 0 < jump < 1 / 4  # tangent, and its jump under the rolling ball's 1/r
    assert is_valid(result.built.body.shape)


def test_g2_rounds_meeting_at_a_mitre_are_refused():
    class Rim(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(BOX[0] * mm, BOX[1] * mm), BOX[2] * mm)
            self.round = Fillet(4 * mm, edges_of=self.body.end, continuity="G2")

    [err] = _errors(_built(Rim()))
    assert "mitre" in err.message and "round that edge first" in err.message


class Rim(Part):
    """A stadium's top rim, one closed chain of tangent edges, rounded by a law."""

    r = (0.5 * mm, 2.5 * mm)

    def build(self):
        self.body = Extrude(Sketch.slot(40 * mm, 20 * mm), 10 * mm)
        self.rim = Fillet(self.r, edges_between=(self.body.end, self.body.side))


def test_a_law_round_a_closed_loop_needs_equal_ends():
    """A closed chain has no start or end: OCCT pulls the radius back to the start's at the seam (on a rounded
    rectangle's rim, 2.37 to 0.47mm within its last 3mm: valid and silent), so a law whose ends differ is refused; one that comes back to its start builds."""
    [err] = _errors(_built(Rim()))
    assert err.code == "feature-failed" and "closed loop" in err.message
    part = Rim()
    part.r = [(0, 1 * mm), (0.5, 2 * mm), (1, 1 * mm)]
    result = _built(part)
    assert not _errors(result) and is_valid(result.built.body.shape)
