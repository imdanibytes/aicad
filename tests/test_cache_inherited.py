"""What a part inherits, and what its features' evaluation reads of the profile, are in its keys: the build cache's
(`aicad.cache.profile_reads`) and the check cache's (`aicad.cache.inherited`)."""
import contextlib

import pytest

from aicad import Assembly, Box, Datum, Grow, N, Part, Sketch, mm
from aicad.cache import BuildCache, inherited, key_material, part_key, profile_reads
from aicad.errors import AicadError
from aicad.kernel.evaluate import evaluate
from aicad.process import grow_rules_of, processes
from aicad.profile import Profile, recording_reads, using


class Bracket(Part):
    def build(self):
        self.p = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.body = Grow(self.p, thickness=10 * mm, space=Sketch.rect(40 * mm, 20 * mm),
                         loads=[Grow.force((15 * mm, 0 * mm), (0 * N, -100 * N))],
                         supports=[Grow.fixed((-15 * mm, 6 * mm)), Grow.fixed((-15 * mm, -6 * mm))])


class Plate(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 4 * mm)


class Frame(Assembly):
    def build(self):
        self.bracket = Bracket()
        self.plate = Plate()


def frame(**declared):
    return type("Declared", (Frame,), declared)().record()


CNC = Profile(process="cnc", material="aluminium_6061")


@pytest.mark.parametrize("other", [
    Profile(process="fdm", material="pla"),
    Profile(process="cnc", material="steel"),
    CNC.with_settings("cnc", cutter=8 * mm),
])
def test_a_grown_part_is_keyed_by_what_its_process_rules_read(other):
    assert part_key(Bracket(), CNC) != part_key(Bracket(), other)


@pytest.mark.parametrize("process", [kind for kind, p in processes().items() if p.grow is not None])
def test_every_process_rules_read_what_the_key_holds_in_any_plane(process):
    """A body whose rules read more is never stored: grown again, minutes each, in every build."""
    profile = Profile(process=process, material={"fdm": "pla", "wood": "oak"}.get(process, "aluminium_6061"))
    part = frame(grain="x").bracket
    for normal in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 1, 1)):
        with recording_reads() as reads, contextlib.suppress(AicadError):  # a tube weldment's refuse
            grow_rules_of(part, profile, normal, thickness=10.0)
        assert reads <= profile_reads(part, profile), normal


def test_a_grown_part_is_not_keyed_by_settings_its_process_does_not_read():
    assert part_key(Bracket(), CNC) == part_key(Bracket(), CNC.with_settings("fdm", nozzle=0.6 * mm))


@pytest.mark.parametrize("process, declared", [
    ("cnc", {"material": "steel"}), ("cast", {"pull_direction": (1, 0, 0)}), ("wood", {"grain": "x"})])
def test_a_grown_part_is_keyed_by_what_its_rules_inherit(process, declared):
    profile = Profile(process=process, material={"wood": "oak"}.get(process, "aluminium_6061"))
    plain, given = frame(), frame(**declared)
    assert part_key(plain.bracket, profile) != part_key(given.bracket, profile)
    assert part_key(plain.plate, profile) == part_key(given.plate, profile)  # its body reads none of it


def test_a_child_named_as_an_inherited_value_is_no_declaration():
    class Holder(Assembly):
        def build(self):
            self.grain = Plate()
            self.bracket = Bracket()

    wood = Profile(process="wood", material="oak")
    named, plain = (dict(key_material(p.bracket, wood)["profile"]) for p in (Holder().record(), frame()))
    assert "part.grain" in named and named == plain


def test_a_check_is_keyed_by_every_value_its_process_inherits():
    wood = Profile(process="wood", material="oak")
    assert inherited(frame().plate, wood) != inherited(frame(grain="y").plate, wood)
    assert inherited(frame().plate, CNC) == inherited(frame(grain="y").plate, CNC)


def test_a_body_that_read_more_than_its_key_holds_is_not_stored(monkeypatch):
    monkeypatch.setattr(Grow, "read_profile", lambda self, profile: None)
    cache, stats = BuildCache(), {"hits": [], "misses": []}
    with using(CNC.with_settings("cnc", cutter=8 * mm)):  # the project's own: a default is its kit's source, keyed
        evaluate(Bracket(), cache, stats=stats)
        evaluate(Bracket(), cache, stats=stats)
    assert stats["hits"] == [] and len(stats["misses"]) == 2
    _, reason = stats["uncacheable"][0]
    assert "cnc.cutter" in reason and "part.process" in reason
