"""Through cuts stop at the wall they start in (2026-10-27, `kernel.walls`; the PC case's finding 1, the drill's
finding 4). A diameter hole or a cut `Extrude` with no depth goes through the material it starts in and no further,
noting the material it left (`hole-stops-at-wall`, `cut-stops-at-wall`); `until="all"` goes through everything,
`until="next"` is the default said outright. A blind depth that runs out of its wall into more material is the
warning `cut-second-wall`. An add `Extrude(until="next")` grows to the faces its section meets first.

Expected values come from the shapes' own sizes: a 60 x 40 x 30mm box hollowed 2mm has its back wall from y = 18 to
20 and its front wall from -20 to -18; a through tool runs `EXIT_MARGIN` (0.5mm) past where it comes out."""
import math

import pytest

from aicad import Datum, Extrude, Holes, Part, Shell, Sketch, build, mm
from aicad.errors import AicadError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import extent_along, is_valid, volume
from aicad.profile import Profile

Y = (0, 0, 0), (0, 1, 0)
Z = (0, 0, 0), (0, 0, 1)


class Case(Part):
    """The hollowed box, open at its top (its floor from z = 0 to 2), with a cut through its back wall (`cut`, x -5
    to 5, z 4 to 10) and a boss (r 6mm, z 2 to 12; the cut leaves it joined at its sides) standing on its floor between the walls, where the old through
    cut ran on into it (the drill's vents); `h` a 3mm hole at the back wall's centre (z 15, over the boss)."""

    kwargs: dict = {}
    hole: dict | None = None

    def build(self):
        self.body = Extrude(Sketch.rect(60 * mm, 40 * mm), 30 * mm)
        self.cavity = Shell(self.body.end, 2 * mm)
        self.boss = Extrude(Sketch.circle(6 * mm).at(0 * mm, 0 * mm, 2 * mm), 10 * mm)
        self.cut = Extrude(Sketch.rect(10 * mm, 6 * mm).on(self.body.side["+v"], (0 * mm, -8 * mm)), cut=True,
                           **self.kwargs)
        if self.hole is not None:
            self.h = Holes(3 * mm, **self.hole).through(self.body.side["+v"])


def case(hole=None, **kwargs) -> Case:
    part = Case()
    part.kwargs, part.hole = kwargs, hole
    return part


def _span(built, ref, axis=Y) -> tuple[float, float]:
    """The extent of every face `ref` names along `axis`."""
    spans = [extent_along(k.face, *axis) for k in built.faces(ref)]
    assert spans, ref
    return min(lo for lo, _ in spans), max(hi for _, hi in spans)


def _codes(result, level=None) -> list[str]:
    return [d.code for d in result.diagnostics if level is None or d.level == level]


def _built(part):
    return build(part, Profile(process="none"))


def test_a_through_cut_stops_at_the_wall_it_starts_in():
    part = case()
    result = _built(part)
    assert result.ok, str(result)
    assert _span(result.built, part.cut.side) == pytest.approx((18, 20))  # the back wall only, not the front
    [note] = [d for d in result.diagnostics if d.code == "cut-stops-at-wall"]
    assert note.level == "info" and "2mm in" in note.message and 'until="all"' in note.message, note.message
    assert "12mm further" in note.message and "case.boss" in note.message, note.message  # the boss, at y = 6


def test_until_next_is_the_default_and_until_all_cuts_every_wall():
    default, said = evaluate(case()), evaluate(case(until="next"))
    assert volume(default.body.shape) == pytest.approx(volume(said.body.shape), rel=1e-9)
    part = case(until="all")
    result = _built(part)
    assert result.ok, str(result)
    assert _span(result.built, part.cut.side) == pytest.approx((-20, 20))
    assert "cut-stops-at-wall" not in _codes(result)


def test_a_through_cut_leaves_a_boss_behind_its_wall_whole():
    """The drill's finding 4: a vent cut through the shell cut a screw boss in two. Cut through everything, the
    window also takes the boss's 6mm slice and the front wall's window."""
    whole, everything = evaluate(case()), evaluate(case(until="all"))
    slab = 2 * (5 * math.sqrt(11) + 36 * math.asin(5 / 6))  # the boss's circle (r 6) within x -5 to 5
    taken = slab * 6 + 10 * 6 * 2
    assert volume(whole.body.shape) - volume(everything.body.shape) == pytest.approx(taken, rel=1e-6)


def test_a_diameter_hole_stops_at_its_wall_and_notes_what_lies_beyond():
    part = case(hole={})
    result = _built(part)
    assert _span(result.built, part.h.wall) == pytest.approx((18, 20))
    [note] = [d for d in result.diagnostics if d.code == "hole-stops-at-wall"]
    assert note.level == "info" and "Ø3mm" in note.message and 'until="all"' in note.message, note.message
    part = case(hole={"until": "all"})
    assert _span(evaluate(part), part.h.wall) == pytest.approx((-20, 20))


@pytest.mark.parametrize("depth, warned", [(39, True), (2, False), (10, False)])
def test_a_blind_cut_into_a_second_wall_warns(depth, warned):
    """39mm runs out of the back wall and into the front; 2mm stays in the back wall; 10mm ends in the air."""
    result = _built(case(depth=depth * mm))
    found = [d for d in result.diagnostics if d.code == "cut-second-wall"]
    assert bool(found) == warned, [d.message for d in result.diagnostics]
    if warned:
        assert found[0].level == "warning" and "14mm in" in found[0].message, found[0].message  # the boss
        assert "drop depth=" in found[0].message and 'until="all"' in found[0].message


def test_a_blind_diameter_hole_into_a_second_wall_warns():
    result = _built(case(hole={"depth": 39 * mm}))
    [found] = [d for d in result.diagnostics if d.code == "cut-second-wall"]
    assert "Ø3mm" in found.message and "38mm in" in found.message, found.message


def test_a_pattern_of_through_cuts_each_stops_at_its_wall():
    class Vents(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(60 * mm, 40 * mm), 30 * mm)
            self.cavity = Shell(self.body.end, 2 * mm)
            self.vents = Extrude(Sketch.slot(12 * mm, 3 * mm).on(self.body.side["+v"])
                                 .at_each([(x * mm, 5 * mm) for x in (-15, 0, 15)]), cut=True)

    part = Vents()
    built = evaluate(part)
    for i in range(3):
        assert _span(built, part.vents[i].side) == pytest.approx((18, 20))


def test_a_window_through_a_tube_reaches_the_curved_wall_s_far_side():
    """The window's sketch lies off the body, so it cuts the first material it meets: the tube's near side. The rays
    inside its section come out of the bore higher than its edges do; the floor that leaves is measured again and
    cut through, and the tube's far side stays whole."""

    class Tube(Part):
        def build(self):
            self.tube = Extrude(Sketch.circle(20 * mm), 40 * mm)
            self.bore = Holes(30 * mm).through(self.tube.end)
            self.side_at = Datum.frame(at=(0 * mm, 25 * mm, 20 * mm), normal="+y")
            self.window = Extrude(Sketch.rect(20 * mm, 10 * mm).on(self.side_at), cut=True)

    part = Tube()
    result = _built(part)
    assert result.ok, str(result)
    lo, hi = _span(result.built, part.window.side)
    edge = math.sqrt(15 ** 2 - 10 ** 2)  # the bore's height under the window's edges, 11.18mm
    assert lo == pytest.approx(edge, abs=1e-3) and hi == pytest.approx(20)
    assert is_valid(result.built.body.shape)


def test_until_next_grows_a_boss_to_the_wall_above_it():
    class Cover(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(60 * mm, 40 * mm), 30 * mm)
            self.cavity = Shell(self.body.start, 2 * mm)  # open at the bottom, its ceiling at z = 28
            self.boss = Extrude(Sketch.circle(3 * mm).at(10 * mm, 0 * mm, 0 * mm), until="next")

    part = Cover()
    built = evaluate(part)
    assert is_valid(built.body.shape)
    assert _span(built, part.boss.side, Z) == pytest.approx((0, 28))


@pytest.mark.parametrize("make, words", [
    (lambda b: Holes(3 * mm, 5 * mm, until="next"), "depth or until"),
    (lambda b: Holes(3 * mm, until="far"), '"next"'),
    (lambda b: Extrude(Sketch.circle(2 * mm).on(b.end), until="all"), "a cut"),
    (lambda b: Extrude(Sketch.circle(2 * mm).on(b.end), cut=True, until="next", offset=1 * mm), "names none"),
    (lambda b: Extrude(Sketch.circle(2 * mm).on(b.end), 5 * mm, cut=True, until="all"), "depth or until"),
])
def test_through_modes_refuse_bad_arguments(make, words):
    class Bad(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(40 * mm, 30 * mm), 20 * mm)
            self.feature = make(self.body)

    with pytest.raises(AicadError, match=words):
        evaluate(Bad())
