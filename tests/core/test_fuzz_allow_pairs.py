"""Fuzzing the allow rule (spec `2026-12-03-aicad-findings-allows-round-two-design.md`, Tests): random findings over
a part's features, pattern instances and face tags (some flags `FlagSets`), against random `allow(on=)` lists and
`on=`/`with_=` pairs, read by `aicad.allows.covered` for a code with no special case (`thin-wall`).

Properties:
- an allow covers a finding only if every flag lies in its targets (on alone: in `on`; a pair: in `on` or `with_`);
- adding a target (to `on`, or to either side of a pair) never uncovers a finding;
- `on=a, with_=b` covers exactly the findings flagging something in `a` and something else in `b` and nothing outside
  both (a `FlagSets` read through either set, chosen per flag: checked against every choice): one flag lying in both
  meets one side only, so `with_` repeating `on` is no wider than a pair of distinct flags;
- the order of a list never matters."""
import itertools

from hypothesis import given
from hypothesis import strategies as st

from aicad import Box, Part, Pose, mm
from aicad.allows import covered
from aicad.core.part_class import FlagSets, ScopedAllow
from aicad.refs.tags import Tag

CODE = "thin-wall"


class Plate(Part):
    """Three plain features and a pattern of three posts."""

    def build(self):
        self.base = Box(60 * mm, 20 * mm, 5 * mm)
        self.rib = Box(2 * mm, 20 * mm, 5 * mm).on(self.base.top)
        self.lip = Box(60 * mm, 2 * mm, 3 * mm).on(self.base.top)
        self.posts = Box(4 * mm, 4 * mm, 4 * mm).on(self.base.bottom).at_each(
            [Pose(-10 * mm, 0 * mm), Pose(0 * mm, 0 * mm), Pose(10 * mm, 0 * mm)])


PART = Plate()
PART.record()
FEATURES = (PART.base, PART.rib, PART.lip, PART.posts)
# what a target can be: a feature or an instance; what a plain flag can be: a feature's face tag or an instance's
TARGETS = (*FEATURES, *(PART.posts[i] for i in range(3)))
FLAGS = (*(Tag(f, "top") for f in FEATURES[:3]), *(Tag(PART.posts, "top", index=i) for i in range(3)))


def inside(target, flag) -> bool:
    """The model of `allow_covers` over these: a tag lies in its feature, and an instance's tag in that instance."""
    if target is flag.feature:
        return True
    return getattr(target, "feature", None) is flag.feature and target.index == flag.index


def in_any(targets, flag) -> bool:
    return any(inside(t, flag) for t in targets)


plain = st.sampled_from(FLAGS)
flag_sets = st.builds(lambda own, cuts: FlagSets(frozenset(own), frozenset(cuts)),
                      st.lists(plain, max_size=2), st.lists(plain, min_size=1, max_size=2))
flags_st = st.lists(st.one_of(plain, flag_sets), min_size=1, max_size=4).map(frozenset)
targets_st = st.lists(st.sampled_from(TARGETS), min_size=1, max_size=3).map(tuple)


def readings(flags):
    """Every way to read the flags as plain ones: a `FlagSets` through either of its (non-empty) sets."""
    options = [[tuple(g) for g in (f.own, f.cuts) if g] if isinstance(f, FlagSets) else [(f,)] for f in flags]
    for choice in itertools.product(*options):
        yield [f for group in choice for f in group]


@given(flags_st, targets_st)
def test_on_alone_covers_exactly_when_every_flag_lies_in_its_targets(flags, on):
    expected = any(all(in_any(on, f) for f in plain_flags) for plain_flags in readings(flags))
    assert covered(ScopedAllow(CODE, "r", on), flags, CODE) == expected


@given(flags_st, targets_st, targets_st)
def test_a_pair_covers_exactly_the_findings_flagging_something_in_each_and_nothing_outside(flags, on, with_):
    expected = any(all(in_any(on + with_, f) for f in fs) and any(x != y and in_any(on, x) and in_any(with_, y)
                                                                    for x in fs for y in fs)
                   for fs in readings(flags))
    assert covered(ScopedAllow(CODE, "r", on, with_), flags, CODE) == expected


@given(flags_st, targets_st, st.lists(st.sampled_from(TARGETS), max_size=2).map(tuple), st.sampled_from(TARGETS),
       st.booleans())
def test_adding_a_target_never_uncovers(flags, on, with_, extra, to_with):
    """A target added to a side the allow has (`with_` only when given: one given turns `on` alone into a pair)."""
    before = covered(ScopedAllow(CODE, "r", on, with_), flags, CODE)
    wider = ScopedAllow(CODE, "r", on, (*with_, extra)) if to_with and with_ else \
        ScopedAllow(CODE, "r", (*on, extra), with_)
    assert not before or covered(wider, flags, CODE)


@given(flags_st, targets_st, st.lists(st.sampled_from(TARGETS), max_size=3).map(tuple), st.randoms())
def test_the_order_of_a_list_never_matters(flags, on, with_, rng):
    shuffled_on, shuffled_with = list(on), list(with_)
    rng.shuffle(shuffled_on)
    rng.shuffle(shuffled_with)
    assert covered(ScopedAllow(CODE, "r", on, with_), flags, CODE) == \
        covered(ScopedAllow(CODE, "r", tuple(shuffled_on), tuple(shuffled_with)), flags, CODE)


@given(flags_st, targets_st)
def test_a_pair_whose_with_repeats_on_is_not_on_alone(flags, on):
    """`on=a, with_=a` covers a finding only when two distinct flags lie in `a`: never one flagging a single thing."""
    pair = covered(ScopedAllow(CODE, "r", on, on), flags, CODE)
    if pair:
        assert any(len(set(fs)) >= 2 and all(in_any(on, f) for f in fs) for fs in readings(flags))
    single = [f for f in flags if not isinstance(f, FlagSets)]
    if len(flags) == 1 and single:
        assert not pair
