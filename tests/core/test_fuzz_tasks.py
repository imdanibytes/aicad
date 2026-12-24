"""Fuzzing build tasks (spec `2026-11-28-aicad-build-tasks-design.md` §2, §5).

Properties:
- a plan of a random `depends` graph puts every dependency before its dependant, holds each task once, ends at the
  named task and holds exactly the tasks reachable from it; it is refused (`bad-profile`, the loop named) exactly when
  a cycle is reachable from the named task;
- a random `[tasks]` table either reads or is refused as `bad-profile` naming a `tasks...` key, never anything else;
  read, every `depends` names a task and a plan of each task stands;
- a run's flags laid over a task (`with_flags`, `aicad run`): each flag given wins, each not given keeps the task's
  field, `-o` adds to and replaces the task's overrides key by key, and a fab export stays heavy;
- a task's `overrides` read exactly when `-o KEY=VALUE` takes each pair (`aicad.cli.parse_override`), a float
  finite, to the pairs `-o` reads; else refused as `bad-profile` at `tasks.t.overrides`."""
import argparse
import math
from itertools import pairwise

from hypothesis import given
from hypothesis import strategies as st

from aicad.cli import parse_override
from aicad.settings import ProfileError
from aicad.tasks import FAB, Task, plan, tasks_from, with_flags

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
    st.sampled_from(["edit", "fast", "medium", "heavy", "exact", "fab", "step", "gcode", "90s", "20min", "2h", "0", "-1",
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
        assert task.level in ("edit", "fast", "medium", "heavy")
        assert task.export != "fab" or task.level == "heavy"


PREFIXES = st.none() | st.lists(st.sampled_from(["min_wall", "turns", "oil", "kit.a"]), max_size=3)
PARAMS = st.dictionaries(st.sampled_from(["x_pos", "y_pos", "wall"]), st.sampled_from(["1mm", "2mm", "3"]), max_size=3)


@given(st.builds(Task, st.just("t"), level=st.sampled_from(["edit", "fast", "medium", "heavy"]),
                 only=st.tuples(st.sampled_from(["a", "b"])), fail_fast=st.booleans(),
                 timeout=st.none() | st.floats(0, 1e4), overrides=PARAMS, export=st.sampled_from([None, FAB, "step"])),
       st.none() | st.sampled_from(["edit", "fast", "medium", "heavy"]), PREFIXES, PREFIXES, PREFIXES,
       st.none() | st.just(True), st.none() | st.floats(0, 1e4), PARAMS)
def test_fuzz_the_line_s_flags_win_over_a_task_s_fields(task, level, only, skip, on, fail_fast, timeout, overrides):
    run = with_flags(task, level=level, only=only, skip=skip, on=on, fail_fast=fail_fast, timeout=timeout,
                     overrides=overrides)
    assert run.level == ("heavy" if task.export == FAB else level or task.level)
    for name, given in (("only", only), ("skip", skip), ("on", on)):
        assert getattr(run, name) == (tuple(given) if given is not None else getattr(task, name))
    assert run.fail_fast == (fail_fast if fail_fast is not None else task.fail_fast)
    assert run.timeout == (timeout if timeout is not None else task.timeout)
    assert run.overrides == {**task.overrides, **overrides}
    assert (run.name, run.depends, run.export, run.target) == (task.name, task.depends, task.export, task.target)


_WORDS = st.sampled_from(["", " ", "x", " x_pos ", "a=b", "3mm", " 150mm ", "3mm -o y=2", "3mm y=2", "-o", "a b"])


@given(st.dictionaries(_WORDS, st.one_of(_WORDS, st.integers(-5, 5), st.floats(allow_nan=True)), max_size=4))
def test_fuzz_a_tasks_overrides_are_what_o_takes(overrides):
    expected = {}
    for k, v in overrides.items():
        try:
            if "=" in k or (isinstance(v, float) and not math.isfinite(v)):
                raise argparse.ArgumentTypeError(k)
            key, value = parse_override(f"{k}={v}")
            expected[key] = value
        except argparse.ArgumentTypeError:
            expected = None
            break
    try:
        got = tasks_from({"t": {"overrides": overrides}}, "project.toml")["t"].overrides
    except ProfileError as err:
        assert expected is None and err.path == "tasks.t.overrides"
    else:
        assert got == expected
