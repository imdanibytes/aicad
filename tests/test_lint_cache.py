"""X1 §5: the CNC lints' findings (`kernel.cnc_lints.findings`, the feature and the B-rep ones) are stored beside each
part's cached body and replayed on a hit.

- A warm build replays them without reading the body again, identical to a cold one and to a build with no cache:
  every field, its source, and its flags (compared by what each tag names: a fresh build has fresh features);
- an `allow(code, on=)` covers a replayed finding as it does a cold one; a part cut by its assembly (a cut key) and a
  pattern's instances (one part key, two paths) replay theirs;
- the entries are on disk: a fresh `BuildCache` on the same directory replays them;
- a change to a profile field the lints read (`[cnc] shop`, `[cnc] cutter`, `[materials]`, `[material] density`) or
  to an ancestor's `shop` misses, and the findings made again are the cold ones under it;
- a body its owner solves (`solved_by_owner`: a belt's band, a cable keep the empty part's key) is never stored;
- the findings read no profile field outside `LINT_FIELDS` (else they are not stored);
- fuzz: random hole layouts on a machined plate, cold, warm and uncached all alike. `ci` profile in the suite;
  `--hypothesis-profile=fuzz` for the long run."""
from dataclasses import fields

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.materials import dense
from aicad import M3, M4, Assembly, Box, Cut, Cylinder, Extrude, Holes, Part, Sketch, Tool, build, hole, mm
from aicad.core.part_class import FlagSets
from aicad.core.units import Quantity
from aicad.diagnostics import Diagnostic
from aicad.kits.machining.kernel import cnc_lints
from aicad.profile import Profile, recording_reads
from tests.helpers import FindingsOnly

CNC = Profile(process="cnc", material="aluminium_6061")


class Plate(Part):
    """A 6061 plate with a small hole, a deep blind hole, M3 taps drilled to their thread's end and a sharp pocket:
    `cnc-small-hole`, `cnc-hole-depth`, `cnc-tap-depth`, `cnc-thread`, `cnc-inside-corner` and `cnc-stock`."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(80 * mm, 50 * mm, 30 * mm)
        self.small = Holes(2 * mm, at=[(-30 * mm, -15 * mm)]).through(self.body.top)
        self.deep = Holes(3 * mm, 27 * mm, at=[(-30 * mm, 15 * mm)]).through(self.body.top)
        self.taps = Holes(hole.tapped(M3), 6 * mm, at=[(25 * mm, -15 * mm), (25 * mm, 15 * mm)]).through(self.body.top)
        self.pocket = Extrude(Sketch.rect(20 * mm, 12 * mm).on(self.body.top), 6 * mm, cut=True)


class Allowed(Plate):
    def build(self):
        super().build()
        self.allow("cnc-small-hole", on=self.small, reason="a pilot, drilled by hand")


class Drill(Tool):
    approach = "+z"

    def build(self):
        self.base = Cylinder(1 * mm, 40 * mm)


class CutInto(Assembly):
    """The plate with a Ø2 drilled into it by its assembly: the plate's body is the cut's (`Built.key` a cut key)."""

    def build(self):
        self.plate = Plate()
        self.drill = Drill().at(0 * mm, 18 * mm, 10 * mm)
        self.bore = Cut(self.plate, by=self.drill)


class Two(Assembly):
    """Two plates: one part key, two paths (each message names its own)."""

    def build(self):
        self.a = Plate()
        self.b = Plate().at(100 * mm, 0 * mm, 0 * mm)


def _holder(shop):
    """An assembly named `Holder` around a plate, its `shop` `shop` (None: none declared): the plate's path and part
    key are the same either way, its effective shop is not."""

    def build(self):
        self.plate = Plate()

    return type("Holder", (Assembly,), {"build": build, **({"shop": shop} if shop else {})})


def _flag(flag) -> object:
    """A flag by what it names: a tag's feature path, role, key and index; a `FlagSets` by both its sets."""
    if isinstance(flag, FlagSets):
        return ("sets", frozenset(map(_flag, flag.own)), frozenset(map(_flag, flag.cuts)))
    return (getattr(flag.feature, "path", flag.feature), flag.role, flag.key, flag.index)


def _seen(diagnostics) -> list:
    """The CNC diagnostics, every field and the flags by what they name, in order."""
    return [(*(getattr(d, f.name) for f in fields(Diagnostic) if f.name != "flags"), frozenset(map(_flag, d.flags)))
            for d in diagnostics if d.code.startswith("cnc-")]


@pytest.fixture
def counted(monkeypatch):
    """How many times the findings were made from a body (a replay makes none)."""
    calls = []
    made = cnc_lints._made

    def counting(node, *args):
        calls.append(node.part.path)
        return made(node, *args)

    monkeypatch.setattr(cnc_lints, "_made", counting)
    return calls


def _three(part_class, profile=CNC):
    """`(uncached, cold, warm)` builds of fresh instances, the last two through one cache."""
    cache = FindingsOnly()
    return (build(part_class(), profile, checks=False), build(part_class(), profile, cache=cache, checks=False),
            build(part_class(), profile, cache=cache, checks=False))


def test_a_warm_build_replays_the_findings_identical_to_a_cold_one(counted):
    plain, cold, warm = _three(Plate)
    codes = {d.code for d in cold.diagnostics}
    assert {"cnc-small-hole", "cnc-hole-depth", "cnc-tap-depth", "cnc-thread", "cnc-inside-corner",
            "cnc-stock"} <= codes, codes
    assert warm.cache["hits"] == ["plate"] and counted == ["plate", "plate"], counted  # the warm one replayed
    assert _seen(warm.diagnostics) == _seen(cold.diagnostics) == _seen(plain.diagnostics)
    assert all(d.flags for d in warm.diagnostics if d.code in cnc_lints.FEATURE_CODES)


def test_the_same_instance_rebuilt_replays_flags_equal_by_identity(counted):
    cache, part = FindingsOnly(), Plate()
    cold = build(part, CNC, cache=cache, checks=False)
    warm = build(part, CNC, cache=cache, checks=False)
    assert counted == ["plate"]
    pairs = [(a, b) for a, b in zip(cold.diagnostics, warm.diagnostics, strict=True) if a.code.startswith("cnc-")]
    assert pairs and all(a == b and a.flags == b.flags for a, b in pairs)


def test_an_allow_covers_a_replayed_finding(counted):
    plain, cold, warm = _three(Allowed)
    [small] = [d for d in warm.diagnostics if d.code == "cnc-small-hole"]
    assert small.suppressed_reason == "a pilot, drilled by hand" and len(counted) == 2
    assert _seen(warm.diagnostics) == _seen(cold.diagnostics) == _seen(plain.diagnostics)


def test_a_cut_part_and_a_patterns_instances_replay_theirs(counted):
    for kind, paths in ((CutInto, ["cut_into.plate"]), (Two, ["two.a", "two.b"])):
        counted.clear()
        plain, cold, warm = _three(kind)
        assert sorted(counted) == sorted(paths * 2), counted  # the uncached build and the cold one; the warm replays
        assert _seen(warm.diagnostics) == _seen(cold.diagnostics) == _seen(plain.diagnostics)
        assert sorted({d.path for d in warm.diagnostics if d.code.startswith("cnc-")}) == paths


@pytest.mark.parametrize("changed", [
    Profile(process="cnc", material="aluminium_6061", sections={"cnc": {"shop": "self"}}),
    Profile(process="cnc", material="aluminium_6061", sections={"cnc": {"cutter": 6 * mm}})])
def test_a_change_to_a_field_the_lints_read_misses(counted, changed):
    cache = FindingsOnly()
    build(Plate(), CNC, cache=cache, checks=False)
    again = build(Plate(), changed, cache=cache, checks=False)
    assert len(counted) == 2, counted
    assert _seen(again.diagnostics) == _seen(build(Plate(), changed, checks=False).diagnostics)
    assert _seen(again.diagnostics) != _seen(build(Plate(), CNC, checks=False).diagnostics)
    assert len(counted) == 4  # the two uncached builds above made theirs too
    build(Plate(), CNC, cache=cache, checks=False)  # each kept apart: both replay
    build(Plate(), changed, cache=cache, checks=False)
    assert len(counted) == 4


def test_the_findings_are_kept_on_disk(counted, tmp_path):
    cold = build(Plate(), CNC, cache=FindingsOnly(tmp_path), checks=False)
    warm = build(Plate(), CNC, cache=FindingsOnly(tmp_path), checks=False)  # a fresh cache: nothing in memory
    assert warm.cache["hits"] == ["plate"] and counted == ["plate"], counted
    assert _seen(warm.diagnostics) == _seen(cold.diagnostics)


class Anonymous(Plate):
    material = None  # the project's: with no `[project] material`, its anonymous one at `[material] density`


@pytest.mark.parametrize("kind, before, after", [
    (Plate, CNC, Profile(process="cnc", material="aluminium_6061",
                         materials={"aluminium_6061": dense("aluminium_6061", "project", 2.8)})),
    (Anonymous, Profile(process="cnc"), Profile(process="cnc", density=Quantity(1.5, "density"))),
])
def test_a_material_or_density_change_misses(counted, kind, before, after):
    cache = FindingsOnly()
    first = build(kind(), before, cache=cache, checks=False)
    again = build(kind(), after, cache=cache, checks=False)
    assert len(counted) == 2, counted
    build(kind(), before, cache=cache, checks=False)  # each kept apart: both replay
    build(kind(), after, cache=cache, checks=False)
    assert len(counted) == 2, counted
    assert _seen(again.diagnostics) == _seen(build(kind(), after, checks=False).diagnostics)
    if kind is Plate:  # its stock's mass is in grams of 6061 at the project's density
        assert _seen(again.diagnostics) != _seen(first.diagnostics)


def test_a_body_its_owner_solves_is_never_stored():
    node = build(Plate(), CNC, cache=FindingsOnly(), checks=False).built
    assert cnc_lints.findings_key(node, CNC) is not None
    owned = type("Owned", (Plate,), {"solved_by_owner": True})
    node.part.__class__ = owned
    assert cnc_lints.findings_key(node, CNC) is None


def test_an_ancestors_shop_misses(counted):
    cache = FindingsOnly()
    send_out = build(_holder(None)(), CNC, cache=cache, checks=False)
    shop = build(_holder("self")(), CNC, cache=cache, checks=False)
    assert shop.cache["hits"] == ["holder.plate"] and counted == ["holder.plate"] * 2, counted
    [before] = [d for d in send_out.diagnostics if d.code == "cnc-small-hole"]
    [after] = [d for d in shop.diagnostics if d.code == "cnc-small-hole"]
    assert (before.level, after.level) == ("warning", "error")  # shop "self" errs at the recommended line


def test_the_findings_read_only_the_keyed_fields():
    result = build(Plate(), CNC, checks=False)
    node = result.built
    for profile in (CNC, Profile(process="cnc", material="aluminium_6061", sections={"cnc": {"cutter": 6 * mm}})):
        node.__dict__.pop("_cnc_findings", None)
        with recording_reads() as reads:
            cnc_lints.findings(node, profile)
        assert reads <= cnc_lints.LINT_FIELDS, reads - cnc_lints.LINT_FIELDS


def test_a_corrupt_entry_is_a_miss_and_is_made_again(counted):
    cache = FindingsOnly()
    cold = build(Plate(), CNC, cache=cache, checks=False)
    key = cnc_lints.findings_key(cold.built, CNC)
    assert key is not None and cache.get(key) is not None
    cache.put(key, b'{"cnc_findings": 1, "diagnostics": [{"faces": [99999]}]}')
    warm = build(Plate(), CNC, cache=cache, checks=False)
    assert len(counted) == 2 and _seen(warm.diagnostics) == _seen(cold.diagnostics)


def test_a_castings_machining_step_replays_and_a_face_more_is_a_miss(counted):
    class Casting(Part):
        material = "grey_iron"
        process = "cast"

        def build(self):
            self.body = Box(60 * mm, 60 * mm, 40 * mm)
            self.slot = Extrude(Sketch.rect(8 * mm, 20 * mm).on(self.body.top), 38 * mm, cut=True)
            self.machined(self.slot, *self.more())

        def more(self):
            return ()

    class Faced(Casting):
        def more(self):
            return (self.body.top,)

    cache = FindingsOnly()
    cold, warm = (build(Casting(), CNC, cache=cache, checks=False) for _ in range(2))
    assert len(counted) == 1 and _seen(warm.diagnostics) == _seen(cold.diagnostics)
    assert any(d.code == "cnc-inside-corner" for d in warm.diagnostics)
    build(Faced(), CNC, cache=cache, checks=False)
    assert len(counted) == 2


# --- fuzz: hole layouts on a machined plate --------------------------------------------------------------------------

HOLE = st.tuples(st.integers(-3, 3), st.integers(-1, 1),  # a grid cell: 10mm apart in x, 12mm in y
                 st.sampled_from([("plain", 2.0), ("plain", 3.0), ("plain", 6.0), ("tapped", M3), ("tapped", M4)]),
                 st.one_of(st.none(), st.sampled_from([4.0, 9.0, 18.0, 24.0])))  # None: through


def _plate(layout):
    holes = list(dict.fromkeys((x, y) for x, y, _, _ in layout))
    chosen = [next(h for h in layout if (h[0], h[1]) == cell) for cell in holes]

    class Fuzzed(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(80 * mm, 40 * mm, 25 * mm)
            for i, (x, y, (kind, size), depth) in enumerate(chosen):
                spec = size * mm if kind == "plain" else hole.tapped(size)
                args = (spec,) if depth is None else (spec, depth * mm)
                setattr(self, f"h{i}", Holes(*args, at=[(x * 10 * mm, y * 12 * mm)]).through(self.body.top))

    return Fuzzed


@given(st.lists(HOLE, min_size=1, max_size=5))
def test_fuzz_hole_layouts_replay_as_they_were_made(layout):
    kind = _plate(layout)
    cache = FindingsOnly()
    plain = build(kind(), CNC, checks=False)
    cold = build(kind(), CNC, cache=cache, checks=False)
    key = cnc_lints.findings_key(cold.built, CNC)
    stored = key is not None and cache.get(key) is not None
    warm = build(kind(), CNC, cache=cache, checks=False)
    assert stored, "the findings were not stored"
    assert _seen(warm.diagnostics) == _seen(cold.diagnostics) == _seen(plain.diagnostics)
