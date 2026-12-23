"""Fuzzing check levels (spec `2026-11-22-aicad-check-levels-design.md` §7): random toy trees whose parts declare
walls of random forms (fast alone, heavy alone, fast-medium-heavy, medium-heavy), each moved or not by `runs_at=`, some
passing and some failing.

Properties:
- a heavier run covers a lighter one: every check a run measures at one level, a run at any heavier level measures
  too (none drops out going up);
- the levels: each result's `level` is the form `aicad.levels.form_at` gives at the run's level, or, where a failure
  at a lighter level held that form, at the level that failed; every declared check is measured or listed above it;
- a check is held only by one that failed at a lighter level;
- a replay is what was measured: after a heavy run on a fresh cache, a run at a lighter level gives, for each check, the
  result the heavy run measured (its heavy form standing in where its lighter form never ran), status and message;
- a lighter level never invents a failure here: these toy forms measure alike, so a check that fails at a lighter
  level fails at heavy too."""
from dataclasses import dataclass

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Part, build, mm
from aicad.cache import BuildCache
from aicad.checks import MinWall, declares
from aicad.levels import LEVELS, form_at, parse


@dataclass(frozen=True)
class HeavyWall(MinWall):
    levels = ("heavy",)


@dataclass(frozen=True)
class GradedWall(MinWall):
    levels = ("fast", "medium", "heavy")


@dataclass(frozen=True)
class MediumWall(MinWall):
    levels = ("medium", "heavy")


KINDS = {"p": MinWall, "h": HeavyWall, "g": GradedWall, "m": MediumWall}
AT = {"-": None, "f": "fast", "m": "medium", "h": "heavy"}


@declares
def wall(kind: str, t, *, name=None):
    return KINDS[kind](t, name=name)


class Leaf(Part):
    """Walls as `spec` says: `<kind><runs_at><t>` each, comma-separated (`g-1,hf50`: a graded wall of 1mm, a heavy wall
    of 50mm moved to fast, which fails: the block's walls are 10mm)."""

    spec = ""  # set from outside (its owner's build): state, keyed by value

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)

    def checks(self):
        for k, item in enumerate(s for s in self.spec.split(",") if s):
            kind, at, t = item[0], AT[item[1]], int(item[2:])
            yield wall(kind, t * mm, name=f"w{k}", **({"runs_at": at} if at else {}))


class Tree(Assembly):
    specs = ("", "", "")  # set from outside: the leaves' walls

    def build(self):
        self.x = _leaf(self.specs[0])
        self.y = _leaf(self.specs[1]).at(20 * mm, 0 * mm, 0 * mm)
        self.z = _leaf(self.specs[2]).at(40 * mm, 0 * mm, 0 * mm)


def _leaf(spec: str) -> Leaf:
    leaf = Leaf()
    leaf.spec = spec
    return leaf


ITEM = st.builds(lambda k, at, t: f"{k}{at}{t}", st.sampled_from(sorted(KINDS)), st.sampled_from(sorted(AT)),
                 st.sampled_from([1, 50]))
SPEC = st.lists(ITEM, max_size=3).map(",".join)


def _tree(a: str, b: str, c: str) -> Tree:
    tree = Tree()
    tree.specs = (a, b, c)
    return tree


def _decls(tree_specs) -> dict:
    """`(path, name) -> declaration` of the walls the specs declare."""
    out = {}
    for path, spec in zip(("tree.x", "tree.y", "tree.z"), tree_specs):
        for k, item in enumerate(s for s in spec.split(",") if s):
            kind, at = item[0], AT[item[1]]
            out[path, f"w{k}"] = KINDS[kind](runs_at=at)
    return out


def _walls(result) -> dict:
    return {(c.path, c.name): c for c in result.checks if c.name.startswith("w")}


def _budget(n: int) -> int:
    return n if settings.default.max_examples <= 25 else settings.default.max_examples


@settings(max_examples=_budget(15))
@given(SPEC, SPEC, SPEC)
def test_fuzz_a_heavier_run_covers_a_lighter_and_each_form_is_the_levels(a, b, c):
    decls = _decls((a, b, c))
    runs = {str(level): build(_tree(a, b, c), level=level) for level in LEVELS}
    for lighter, heavier in zip(LEVELS, LEVELS[1:]):
        assert set(_walls(runs[lighter])) <= set(_walls(runs[heavier]))
    for level, result in runs.items():
        walls = _walls(result)
        above = {(x.path, x.name) for x in result.above if x.name.startswith("w")}
        for key, decl in decls.items():
            form = form_at(decl, level)
            waits = {x.held for x in result.above if (x.path, x.name) == key} - {None}
            if waits:  # held: it has the form of the level that failed, if any
                [label] = waits
                failed = next(k for k in walls if label == f"{k[0]}: {k[1]}")
                stage = parse(decls[failed].runs_at or walls[failed].level)
                assert walls[failed].status == "fail" and stage < parse(decl.runs_at or form)
                form = form_at(decl, stage)
            if form is None:
                assert key not in walls and key in above
            else:
                assert walls[key].level == str(form)
        for key, check in walls.items():  # a failure at a lighter level is a failure at heavy
            if check.status == "fail":
                assert _walls(runs["heavy"])[key].status == "fail"


@settings(max_examples=_budget(10))
@given(SPEC, SPEC, SPEC, st.sampled_from(["fast", "medium"]))
def test_fuzz_a_replay_at_a_lighter_level_is_what_the_heavy_run_measured(tmp_path_factory, a, b, c, lighter):
    cache = BuildCache(tmp_path_factory.mktemp("levels") / ".aicad" / "cache")
    heavy = _walls(build(_tree(a, b, c), cache=cache, level="heavy"))
    light = build(_tree(a, b, c), cache=cache, level=lighter)
    walls = _walls(light)
    assert set(walls) <= set(heavy)
    for key, check in walls.items():  # replayed, its heavy form standing in where its lighter one never ran
        assert (check.status, check.message, check.level) == (heavy[key].status, heavy[key].message,
                                                              heavy[key].level)
    assert not [m for m in light.check_cache["misses"] if ": w" in m]  # none measured again
