"""Fail fast (#62): `aicad build --fail-fast` (`build(fail_fast=True)`) runs the checks cheapest first, by their last
measured seconds, and stops at the first that fails; the build is partial, its counts line naming where it stopped.
And checks in parallel keep those that share a reading (`Declaration.shares`: the fluid kit's chambers) in one
process, one after another, so it is made once."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import Box, Part, build, check, mm
from aicad.checks import CheckFilter
from aicad.cli import main
from aicad.kernel import check_pool

FAILS_SECOND = """from aicad import Box, Part, check, mm


class Kit(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)

    def checks(self):
        yield check("first", True)
        yield check("second", False, measured=1 * mm, expected="2mm")
        yield check("third", True)
        yield check("fourth", False, measured=1 * mm, expected="3mm")
"""


class Kit(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)

    def checks(self):
        yield check("first", True)
        yield check("second", False, measured=1 * mm, expected="2mm")
        yield check("third", True)
        yield check("fourth", False, measured=1 * mm, expected="3mm")


class Clean(Kit):
    def checks(self):
        yield check("first", True)
        yield check("second", True)


def test_fail_fast_stops_at_the_first_failure():
    result = build(Kit(), fail_fast=True)
    assert [c.name for c in result.checks] == ["first", "second"]
    assert result.checks[-1].status == "fail"
    assert result.partial is not None and result.partial.stopped == "kit: second"
    assert (result.partial.run, result.partial.of) == (2, 4)
    assert not result.ok
    said = result.to_dict()["partial"]
    assert said["fail_fast"] is True and said["stopped"] == "kit: second" and said["passed"] is False
    assert result.partial.text() == "2 of 4 checks run (--fail-fast: stopped at its first failure, kit: second)"


def test_fail_fast_with_nothing_failing_runs_them_all():
    result = build(Clean(), fail_fast=True)
    assert [c.name for c in result.checks] == ["first", "second"] and all(c.status == "pass" for c in result.checks)
    assert result.partial.stopped is None and (result.partial.run, result.partial.of) == (2, 2)
    assert result.partial.text() == "2 of 2 checks run (--fail-fast)"


def test_fail_fast_composes_with_skip():
    result = build(Kit(), skip="second", fail_fast=True)
    assert [c.name for c in result.checks] == ["first", "third", "fourth"]
    assert result.partial.stopped == "kit: fourth" and (result.partial.run, result.partial.of) == (3, 4)
    assert result.partial.text() == "3 of 4 checks run (--skip second --fail-fast: stopped at its first failure, kit: fourth)"


def test_the_filter_says_fail_fast():
    assert CheckFilter.of(None, None) is None
    chosen = CheckFilter.of(None, None, fail_fast=True)
    assert chosen.fail_fast and chosen.wants("anything") and chosen.text() == "--fail-fast"


def test_the_cli_flag(tmp_path, capsys):
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "kit.py").write_text(FAILS_SECOND)
    code = main(["build", "kit.py", "--root", str(tmp_path), "--fail-fast", "--brief"])
    out = capsys.readouterr().out
    assert code == 1
    assert "2 of 4 checks run (--fail-fast: stopped at its first failure, kit: second)" in out


def test_checks_that_share_a_reading_are_taken_as_one():
    order = check_pool.units([5.0, 30.0, 6.0, 7.0, 1.0], [None, None, "x", "x", "x"])
    assert order == [[1], [2, 3, 4], [0]]  # one process takes the three, one after another, in their order


@given(st.lists(st.floats(0.0, 100.0), min_size=1, max_size=12),
       st.lists(st.sampled_from([None, "a", "b"]), min_size=12, max_size=12))
def test_each_task_is_in_one_unit_and_each_key_together(costs, keys):
    together = keys[:len(costs)]
    order = check_pool.units(costs, together)
    assert sorted(i for unit in order for i in unit) == list(range(len(costs)))
    for key in ("a", "b"):
        assert len([unit for unit in order if any(together[i] == key for i in unit)]) <= 1


def test_the_build_orders_run_before_the_other_checks_of_their_cost():
    """#18: a pack's export spent 99 minutes on its other checks before its build orders refused it."""
    from aicad import Assembly, build_order

    class Two(Assembly):
        def build(self):
            self.a, self.b = Clean(), Clean().at(100 * mm, 0 * mm, 0 * mm)
            self.c = Clean().at(200 * mm, 0 * mm, 0 * mm)

        def checks(self):
            yield check("other", False, runs_at="heavy")
            yield build_order(self, order=[self.a, self.b, self.c])

    result = build(Two(), level="heavy", fail_fast=True)
    assert [c.name for c in result.checks if c.path == "two"] == ["other", "build_order"]
    assert result.partial.stopped == "two: other" and result.checks[-1].passed
