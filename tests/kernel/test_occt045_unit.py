"""R1 batch 9: OCCT-045 at the aicad level. A rigid sweep read two solids 168mm apart as touching, at the location
midway between their true nearest points: the faces' distance was right, and `_Unit.holds` set it to 0 by
classifying a vertex far outside the other solid's box as IN. `BRepClass3d_SolidClassifier` answers so only for a
solid it loads as a hole in space (an inside-out solid: everything outside its box is IN), and aicad trusted the
classifier for such points and never checked a unit's solids' orientation. Here an inside-out solid (a placed box
reversed, as the probe's unit read) stands 168mm from another: the unit now reads them apart."""
import pytest

from aicad import Assembly, Box, Part, mm
from aicad.kernel import measure
from aicad.kernel.evaluate import evaluate
from aicad.kernel.measure import _Unit

GAP = 167.96


class Knob(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 20 * mm)


class Pair(Assembly):
    def build(self):
        self.screw = Knob()
        self.base = Knob().at((20 + GAP) * mm, 0 * mm, 0 * mm)


@pytest.fixture(scope="module")
def pair():
    return evaluate(Pair())


def _inside_out(built):
    return built.shape.Reversed()


@pytest.mark.parametrize("which", ["base", "screw"])
def test_an_inside_out_solid_is_measured_as_the_solid_it_bounds(pair, monkeypatch, which):
    real = measure._shape
    monkeypatch.setattr(measure.distance, "_shape", lambda b: _inside_out(b) if b.part.name == which else real(b))
    screw, base = (_Unit(pair.children[k]) for k in ("screw", "base"))
    held: list = []
    value, pairs = screw.distance(base, held=held)
    assert value == pytest.approx(GAP, abs=1e-6) and not held, (value, held)
    assert not base.holds(screw.points) and not screw.holds(base.points)


def test_a_point_outside_a_solids_box_is_never_inside_it(pair, monkeypatch):
    """The classifier OCCT-045 suspected: one that loads a solid as a hole in space, so calls a point far outside
    it IN. The unit asks it only about points inside the solid's own box."""
    from OCP.TopAbs import TopAbs_IN

    class Holey:
        def Load(self, solid):
            pass

        def Perform(self, point, tol):
            pass

        def State(self):
            return TopAbs_IN

    monkeypatch.setattr(measure.distance, "BRepClass3d_SolidClassifier", Holey)
    base, screw = _Unit(pair.children["base"]), _Unit(pair.children["screw"])
    assert not base.holds(screw.points)
    value, _ = screw.distance(base)
    assert value == pytest.approx(GAP, abs=1e-6)


def test_a_kept_piece_reading_says_it_was_held_whoever_asked_first():
    """#184: the first reader of a piece did not ask whether the reading rested on a containment, and the kept reading
    then told the next one, who did ask, that it had not."""
    from OCP.gp import gp_Ax1, gp_Trsf

    from aicad.kernel.measure import distance

    class Box_:
        def Distance(self, other):
            return 0.0

    class Piece:
        def box_at(self, trsf):
            return Box_()

        def distance(self, other, mine, theirs, near, mark):
            if mark is not None:
                mark.append(True)
            return 0.0, [((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))]

    pieces = object.__new__(distance._Pieces)
    pieces.parts, pieces.keys = [Piece()], [((0.0, 0.0, 0.0), "p0")]
    other = type("Other", (), {"box_at": lambda self, trsf: Box_()})()
    turned = gp_Trsf()
    turned.SetRotation(gp_Ax1(), 0.3)
    for at in (None, turned):
        other.__dict__.clear()
        pieces.distance(other, at, at)
        held: list = []
        pieces.distance(other, at, at, held=held)
        assert held == [True]
