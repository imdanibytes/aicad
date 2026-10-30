"""Design chains (`aicad.supply`): pure properties (run under the `ci` and `fuzz` Hypothesis profiles,
`--hypothesis-profile=fuzz` for the long run).

- A grade does not depend on which way round a blank's plan lies, nor on the order of the envelope's plan sides.
- A larger envelope never grades a need worse; a refused need always says why, an ok one never does.
- `match` picks a maker no worse than any machine's own grade.
- A lock reads back as written; the diff of a set against itself is empty, and against a changed one names the field."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.supply import MARGINAL, NONE, OK, Capability, Need, can_make, diff, lock, match, read_lock

side = st.floats(1, 2000, allow_nan=False)
sizes = st.tuples(side, side, st.floats(0.5, 200, allow_nan=False))
materials = st.sampled_from(["mdf", "aluminium_6061", "steel", "petg", "carbon_epoxy"])
processes = st.sampled_from(["cnc", "turn"])
grades = st.sampled_from([OK, f"{MARGINAL}: why"])


@st.composite
def capabilities(draw, name=None):
    env = draw(sizes)
    mats = draw(st.dictionaries(st.sampled_from(["wood", "aluminium", "steel", "plastic"]), grades, max_size=4))
    marginal = draw(st.one_of(st.none(), st.floats(0, 100, allow_nan=False)))
    return Capability(name or draw(st.sampled_from(["a", "b", "c"])), "1", draw(processes), env, mats,
                      thick_marginal=None if marginal is None else env[2] + marginal)


needs = st.builds(lambda p, m, s: Need("d", "p", p, m, s), processes, materials, sizes)
RANK = {OK: 0, MARGINAL: 1, NONE: 2}


@given(capabilities(), needs)
def test_a_grade_ignores_which_way_round_the_plan_lies(cap, need):
    turned = Need(need.design, need.part, need.process, need.material, (need.size[1], need.size[0], need.size[2]))
    swapped = Capability(cap.machine, cap.version, cap.process, (cap.envelope[1], cap.envelope[0], cap.envelope[2]),
                         cap.materials, thick_marginal=cap.thick_marginal)
    assert can_make(cap, need) == can_make(cap, turned) == can_make(swapped, need)


@given(capabilities(), needs, st.floats(0, 500, allow_nan=False))
def test_a_larger_envelope_never_grades_worse_and_a_grade_says_why(cap, need, more):
    grade, why = can_make(cap, need)
    big = Capability(cap.machine, cap.version, cap.process, tuple(v + more for v in cap.envelope), cap.materials,
                     thick_marginal=None if cap.thick_marginal is None else cap.thick_marginal + more)
    assert RANK[can_make(big, need)[0]] <= RANK[grade]
    assert bool(why) == (grade != OK)


@given(st.lists(capabilities(), max_size=4), needs)
def test_the_maker_is_the_best_grade_of_any_machine(caps, need):
    [m] = match([need], caps)
    best = min((RANK[can_make(c, need)[0]] for c in caps), default=RANK[NONE])
    assert RANK[m.grade] == best and (m.machine is None) == (best == RANK[NONE]) and m.reasons is not None


@given(st.lists(capabilities(), max_size=3, unique_by=lambda c: (c.machine, c.process)), capabilities("z"))
def test_a_lock_reads_back_and_its_diff_names_changes(caps, other):
    assert read_lock(lock(caps)) == sorted(caps, key=lambda c: (c.machine, c.process))
    assert diff(caps, caps) == []
    assert diff(caps, caps + [other]) == [f"z ({other.process}): new"]
