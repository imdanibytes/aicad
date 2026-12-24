"""A part's saved steps (`aicad.kernel.timeline`): an edit runs only what follows it, and builds what a cold build does."""
import pytest

from aicad import Box, Combine, Cylinder, Holes, Length, Part, mm
from aicad.cache import BuildCache
from aicad.core.graph import ModelError
from aicad.kernel import timeline
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import faces_of, volume_props
from aicad.kernel.timeline import body_after
from aicad.project import build_file
from aicad.run_context import on_feature


class Bracket(Part):
    pocket: Length = 6 * mm
    bore: Length = 5 * mm

    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 10 * mm)
        self.boss = Cylinder(12 * mm, 12 * mm).on(self.plate.top)
        self.root = Holes(4 * mm, at=[(-24 * mm, 0 * mm)]).through(self.plate.top)
        self.well = Holes(self.pocket, at=[(24 * mm, 0 * mm)]).through(self.plate.top)
        self.eye = Holes(self.bore).through(self.boss.top)


def _say(shape):
    tags = sorted(sorted(map(str, ts)) for ts in shape.table.faces.values())
    return tags, pytest.approx(volume_props(shape.shape).Mass()), len(faces_of(shape.shape))


def _ran(part, cache):
    ran = []
    token = on_feature.set(lambda feature: ran.append(feature.name))
    try:
        return evaluate(part, cache), ran
    finally:
        on_feature.reset(token)


@pytest.fixture(autouse=True)
def every_step(monkeypatch):
    monkeypatch.setattr(timeline, "EVERY", 0.0)


def test_an_edit_runs_only_what_follows_it():
    cache = BuildCache()
    _, ran = _ran(Bracket(), cache)
    assert ran == ["plate", "boss", "root", "well", "eye"]
    built, ran = _ran(Bracket(bore=7 * mm), cache)
    assert ran == ["eye"]
    assert _say(built.body) == _say(evaluate(Bracket(bore=7 * mm)).body)
    built, ran = _ran(Bracket(pocket=8 * mm, bore=7 * mm), cache)
    assert ran == ["well", "eye"]
    assert _say(built.body) == _say(evaluate(Bracket(pocket=8 * mm, bore=7 * mm)).body)


def test_a_saved_step_changes_nothing_a_part_reads():
    """Its keys are read outside what the body's profile reads are recorded in: the part is still cached whole."""
    cache = BuildCache()
    evaluate(Bracket(), cache)
    stats = {"hits": [], "misses": []}
    evaluate(Bracket(), cache, stats=stats)
    assert (len(stats["hits"]), stats["misses"]) == (1, [])


@pytest.mark.parametrize("cached", [False, True])
def test_a_part_reads_as_it_was_after_a_step(cached):
    part, cache = Bracket(), BuildCache() if cached else None
    before = body_after(part, part.boss, cache)
    whole = evaluate(part, cache).body
    assert {t.role for ts in before.table.faces.values() for t in ts} == {"start", "end", "side"}
    assert volume_props(before.shape).Mass() > volume_props(whole.shape).Mass()
    assert _say(body_after(part, part.features[-1], cache)) == _say(whole)
    assert _say(body_after(part, part.boss, cache)) == _say(before)  # saved now, and nothing after it run


def test_a_step_of_another_part_is_refused():
    with pytest.raises(ModelError, match="is not one of"):
        other = Bracket()
        other.record()
        body_after(Bracket(), other.boss)


class Cored(Part):
    """A body made beside the part's and taken away at the end."""

    bore: Length = 5 * mm

    def build(self):
        self.core = Box(20 * mm, 20 * mm, 30 * mm).apart()
        self.block = Box(40 * mm, 40 * mm, 20 * mm)
        self.neck = Cylinder(4 * mm, 12 * mm).on(self.core.top)
        self.eye = Holes(self.bore, at=[(15 * mm, 15 * mm)]).through(self.block.top)
        self.hollow = Combine(self.core, how="cut")


def test_bodies_apart_are_saved_too():
    cache = BuildCache()
    _ran(Cored(), cache)
    built, ran = _ran(Cored(bore=6 * mm), cache)
    assert ran == ["eye", "hollow"]
    assert _say(built.body) == _say(evaluate(Cored(bore=6 * mm)).body)


def test_a_body_apart_reads_as_it_was():
    part = Cored()
    part.record()
    assert {t.feature.name for ts in body_after(part, part.neck).table.faces.values() for t in ts} == {"core", "neck"}


MOVED = """\
{pad}from aicad import M4, Box, Holes, Part, hole, mm


class Plate(Part):
    def build(self):
        self.body = Box(60 * mm, 40 * mm, 10 * mm)
        self.screws = Holes(hole.clearance(M4)).through(self.body.top)
"""


def test_a_line_that_moves_runs_nothing(tmp_path):
    """A hole's spec keeps the line it was written on, for messages: the body is the last build's, byte for byte."""
    cache, file, ran = BuildCache(), tmp_path / "plate.py", []
    for pad in ("", "# a comment\n\n"):
        file.write_text(MOVED.format(pad=pad))
        token = on_feature.set(lambda feature: ran.append(feature.name))
        try:
            assert build_file(str(file), cache=cache, checks=False).ok
        finally:
            on_feature.reset(token)
    assert ran == ["body", "screws"]
