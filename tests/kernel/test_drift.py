"""A name an edit moved onto another face is found (`aicad.kernel.drift`), and one that only moved is not."""
from aicad import Cylinder, Extrude, Length, Part, Sketch, mm
from aicad.kernel.drift import retargets
from aicad.kernel.evaluate import evaluate
from aicad.kernel.fingerprint import describe

CORNERS = {"low": (0, 0), "right": (60, 0), "top": (60, 30), "left": (0, 30)}


class Counted(Part):
    corners: Length = 0 * mm

    def points(self):
        rows = dict(CORNERS)
        if self.corners > 0 * mm:
            rows = {"low": (0, 0), "nose": (30, -8), **{k: v for k, v in rows.items() if k != "low"}}
        return {k: (u * mm, v * mm) for k, (u, v) in rows.items()}

    def build(self):
        self.plate = Extrude(Sketch.polygon(points=list(self.points().values())), 12 * mm)
        self.boss = Cylinder(3 * mm, 8 * mm).on(self.plate.side[1])


class Named(Counted):
    def build(self):
        self.plate = Extrude(Sketch.polygon(points=self.points()), 12 * mm)
        self.boss = Cylinder(3 * mm, 8 * mm).on(self.plate.side["right"])


class Longer(Part):
    reach: Length = 60 * mm

    def build(self):
        self.plate = Extrude(Sketch.rect(self.reach, 30 * mm), 12 * mm)
        self.boss = Cylinder(3 * mm, 8 * mm).on(self.plate.side["+u"])


def _edit(cls, **change):
    return retargets(describe(evaluate(cls())), evaluate(cls(**change)))


def test_a_counted_edge_that_an_inserted_corner_moved():
    (found,) = _edit(Counted, corners=1 * mm)
    assert (found.user, found.name.split(".")[-1], found.now.split(".")[-1]) == ("counted.boss", "side[1]", "side[2]")
    assert 70 < found.turned < 110


def test_a_named_edge_keeps_its_face():
    assert _edit(Named, corners=1 * mm) == []


def test_a_face_that_only_moved_is_no_retarget():
    assert _edit(Longer, reach=90 * mm) == []
