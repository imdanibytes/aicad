"""`cut-second-wall` per hole (findings and allows round two, #55.2): a blind hole's or cut's depth that runs out of
its wall and into more material flags the pattern instance that does (or the feature, when it is no pattern), one
finding per instance, so `allow("cut-second-wall", on=self.holes[2])` covers that hole alone; the note names the hole;
the flags survive the build cache. `Holes(d, depth, until="all")` goes to its depth through every wall on the way, as
meant: no warning.

The part: a 4mm base plate (z 0 to 4), a 10mm gap, a 4mm top plate (z 14 to 18), joined by a spine at one end; three
2mm pads on the top plate at x -5, 5 and 15 (z 18 to 20); under the third, a boss on the base up to z 10. A 12mm hole
down from each pad ends at z 8: in the gap, except under the third pad, where it runs into the boss 10mm in."""
import pytest

from aicad import Extrude, Holes, Part, Sketch, build, hole, M3, mm
from aicad.core.graph import FeatureInstance
from aicad.errors import AicadError
from aicad.kernel import serialize
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import volume
from aicad.profile import Profile
from tests.helpers import FindingsOnly

NONE = Profile(process="none")
PADS = (-5, 5, 15)


class Pads(Part):
    """The part above; `holes` how the holes are made (`pattern`: a Holes through the pads' ends, `offsets`: one Holes
    at the three pads' offsets on the top plate, `spec`: a spec hole through the pads, `cut`: a cut Extrude on each
    pad), `kw` more of its arguments, `accepts` the `(code, target name, index)` it allows."""

    holes: str = "pattern"
    kw: dict = {}
    accepts: tuple = ()

    def build(self):
        self.base = Extrude(Sketch.rect(60 * mm, 20 * mm), 4 * mm)
        self.spine = Extrude(Sketch.rect(10 * mm, 20 * mm).at(-25 * mm, 0 * mm, 4 * mm), 10 * mm)
        self.top = Extrude(Sketch.rect(60 * mm, 20 * mm).at(0 * mm, 0 * mm, 14 * mm), 4 * mm)
        self.boss = Extrude(Sketch.circle(3 * mm).at(15 * mm, 0 * mm, 4 * mm), 6 * mm)
        self.pads = Extrude(Sketch.circle(4 * mm).on(self.top.end).at_each([(x * mm, 0 * mm) for x in PADS]), 2 * mm)
        if self.holes == "pattern":
            self.drill = Holes(3 * mm, 12 * mm, **self.kw).through(self.pads.end)
        elif self.holes == "offsets":  # from the top plate's face: 10mm reaches z 4, the base's top, only under the boss
            self.drill = Holes(3 * mm, 10 * mm, at=[(x * mm, 0 * mm) for x in PADS], **self.kw).through(self.top.end)
        elif self.holes == "spec":
            self.drill = Holes(hole.clearance(M3), 12 * mm, **self.kw).through(self.pads.end)
        else:
            self.drill = Extrude(Sketch.circle(1.5 * mm).on(self.pads.end), 12 * mm, cut=True)
        for code, name, index in self.accepts:
            target = getattr(self, name)
            self.allow(code, on=target if index is None else target[index], reason="meant to meet the boss")


def pads(**attrs) -> Pads:
    return type("P", (Pads,), attrs)()


def _found(result) -> list:
    return [d for d in result.diagnostics if d.code == "cut-second-wall"]


@pytest.mark.parametrize("holes", ["pattern", "spec", "cut"])
def test_the_instance_that_runs_into_a_second_wall_is_flagged_and_named(holes):
    part = pads(holes=holes)
    [d] = _found(build(part, NONE))
    assert d.level == "warning" and d.flags == frozenset({FeatureInstance(part.drill, 2)}), d.flags
    assert d.subject == ("drill[2]",), d.subject
    assert d.message.startswith("drill[2]: ") and "10mm in" in d.message and "boss" in d.message, d.message


def test_an_allow_on_the_instance_covers_it_and_one_on_another_does_not():
    [d] = _found(build(pads(accepts=(("cut-second-wall", "drill", 2),)), NONE))
    assert d.suppressed_reason == "meant to meet the boss"
    result = build(pads(accepts=(("cut-second-wall", "drill", 1),)), NONE)
    [d] = _found(result)
    assert d.suppressed_reason is None
    [unused] = [u for u in result.diagnostics if u.code == "unused-allow"]
    assert "on=p.drill[1]" in unused.message or "drill[1]" in unused.message, unused.message


def test_an_allow_on_the_feature_covers_every_instance():
    [d] = _found(build(pads(accepts=(("cut-second-wall", "drill", None),)), NONE))
    assert d.suppressed_reason == "meant to meet the boss"


def test_a_holes_with_several_offsets_flags_the_feature_and_names_the_offset():
    part = pads(holes="offsets")
    [d] = _found(build(part, NONE))
    assert d.flags == frozenset({part.drill}) and d.subject == ("drill",), (d.flags, d.subject)
    assert "the hole (Ø3mm, depth=10mm) at (15, 0)mm runs out" in d.message, d.message
    [d] = _found(build(pads(holes="offsets", accepts=(("cut-second-wall", "drill", None),)), NONE))
    assert d.suppressed_reason is not None


@pytest.mark.parametrize("holes", ["pattern", "offsets", "spec"])
def test_until_all_with_a_depth_goes_through_every_wall_to_it_with_no_warning(holes):
    plain, meant = pads(holes=holes), pads(holes=holes, kw={"until": "all"})
    a, b = build(plain, NONE), build(meant, NONE)
    assert _found(a) and not _found(b), [d.message for d in b.diagnostics]
    assert b.ok, str(b)
    assert volume(b.built.body.shape) == pytest.approx(volume(a.built.body.shape), abs=1e-6)  # the same depth


def test_until_next_with_a_depth_is_still_refused():
    with pytest.raises(AicadError, match="depth or until"):
        evaluate(pads(kw={"until": "next"}))


def test_the_flags_survive_the_build_cache():
    """The second build reads the body back from the cache, its notes with it (format 11), and lints it again (this
    cache keeps no whole build's lints, `FindingsOnly`): the allow on the instance covers the loaded note."""
    cache, kind = FindingsOnly(None), type(pads(accepts=(("cut-second-wall", "drill", 2),)))
    first = build(kind(), NONE, cache=cache, checks=False)
    again = build(kind(), NONE, cache=cache, checks=False)
    assert first.cache["misses"] and again.cache["hits"] and not again.cache["misses"], (first.cache, again.cache)
    for result in (first, again):
        [d] = _found(result)
        assert d.suppressed_reason == "meant to meet the boss" and d.subject == ("drill[2]",), d
        assert d.flags == frozenset({FeatureInstance(result.built.part.drill, 2)})


def test_a_note_s_flags_round_trip_through_serialization():
    notes = (("f", "cut-second-wall", "m", (FeatureInstance("f", 2), "g")), ("f", "hole-stops-at-wall", "n"))
    rows = serialize._notes_json(notes, str)
    assert rows == [["f", "cut-second-wall", "m", [["f", 2], ["g", None]]], ["f", "hole-stops-at-wall", "n"]]
    assert serialize._load_notes(rows, lambda p: p) == notes
    with pytest.raises(serialize.SerializeError):
        serialize._load_notes([["f", "c", "m", [["f", "2"]]]], lambda p: p)
