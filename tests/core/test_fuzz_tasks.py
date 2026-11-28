"""Fuzzing build tasks (spec `2026-11-28-aicad-build-tasks-design.md` §2, §5).

Properties:
- a plan of a random `depends` graph puts every dependency before its dependant, holds each task once, ends at the
  named task and holds exactly the tasks reachable from it; it is refused (`bad-profile`, the loop named) exactly when
  a cycle is reachable from the named task;
- a random `[tasks]` table either reads or is refused as `bad-profile` naming a `tasks...` key, never anything else;
  read, every `depends` names a task and a plan of each task stands."""
from itertools import pairwise

from hypothesis import given
from hypothesis import strategies as st

from aicad.settings import ProfileError
from aicad.tasks import Task, plan, tasks_from

NAMES = ("a", "b", "c", "d", "e", "f")


@st.composite
def graphs(draw):
    names = draw(st.lists(st.sampled_from(NAMES), min_size=1, max_size=len(NAMES), unique=True))
    deps = {n: tuple(draw(st.lists(st.sampled_from(names), max_size=3, unique=True))) for n in names}
    return {n: Task(n, depends=deps[n]) for n in names}, draw(st.sampled_from(names))


def _reachable(tasks, name) -> set:
    seen, todo = set(), [name]
    while todo:
        n = todo.pop()
        if n not in seen:
            seen.add(n)
            todo += tasks[n].depends
    return seen


def _cyclic(tasks, name) -> bool:
    """A cycle among the tasks reachable from `name` (colour marking, apart from `plan`'s walk)."""
    state = {}

    def visit(n) -> bool:
        if state.get(n) == "open":
            return True
        if state.get(n) == "done":
            return False
        state[n] = "open"
        found = any(visit(d) for d in tasks[n].depends)
        state[n] = "done"
        return found

    return visit(name)


@given(graphs())
def test_fuzz_a_plan_puts_each_dependency_first_once_or_names_the_cycle(graph):
    tasks, name = graph
    try:
        steps = plan(tasks, name)
    except ProfileError as err:
        assert _cyclic(tasks, name)
        loop = err.message.removeprefix("a cycle of depends: ").split(" -> ")
        assert loop[0] == loop[-1] and len(loop) >= 2
        assert all(b in tasks[a].depends for a, b in pairwise(loop))
        assert err.path == f"tasks.{loop[0]}.depends"
        return
    assert not _cyclic(tasks, name)
    order = [t.name for t in steps]
    assert order[-1] == name
    assert len(order) == len(set(order))
    assert set(order) == _reachable(tasks, name)
    for k, task in enumerate(order):
        assert all(order.index(d) < k for d in tasks[task].depends)


KEYS = ("description", "target", "level", "only", "skip", "on", "fail_fast", "timeout", "overrides", "depends",
        "export", "levels", "")
VALUES = st.one_of(
    st.sampled_from(["fast", "medium", "heavy", "exact", "fab", "step", "gcode", "90s", "20min", "2h", "0", "-1",
                     "soon", "", "parts/a.py", "verify", "a", "build"]),
    st.booleans(), st.integers(-5, 5000), st.floats(allow_nan=True, allow_infinity=True),
    st.lists(st.sampled_from(["verify", "a", "b", "walls_ok", "", "zz"]), max_size=3),
    st.lists(st.integers(), max_size=2),
    st.dictionaries(st.sampled_from(["x_pos", "n"]), st.one_of(st.text(max_size=4), st.integers(), st.booleans()),
                    max_size=2),
)
TASK_NAMES = st.sampled_from(["a", "b", "build", "verify", "fab", "release", "Bad", "x y", "probe-pose"])
TABLES = st.dictionaries(
    st.one_of(st.sampled_from(["target", "level", "timeout", "fail_fast", "overrides", "only"]), TASK_NAMES),
    st.one_of(VALUES, st.dictionaries(st.sampled_from(KEYS), VALUES, max_size=4)),
    max_size=5,
)


@given(TABLES)
def test_fuzz_a_tasks_table_reads_or_is_refused_as_bad_profile(table):
    try:
        tasks = tasks_from(table, "project.toml")
    except ProfileError as err:
        assert err.code == "bad-profile"
        assert err.source == "project.toml"
        assert err.path == "tasks" or err.path.startswith("tasks.")
        return
    for name, task in tasks.items():
        assert all(d in tasks for d in task.depends)
        assert plan(tasks, name)[-1] is task
        assert task.level in ("fast", "medium", "heavy")
        assert task.export != "fab" or task.level == "heavy"
