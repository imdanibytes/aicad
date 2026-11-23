"""Fail fast (#62): `aicad build --fail-fast` (`build(fail_fast=True)`) runs the checks cheapest first, by their last
measured seconds, and stops at the first that fails; the build is partial, its counts line naming where it stopped.
And the parallel plan keeps the checks that share a reading (`Declaration.shares`: the fluid kit's chambers) in one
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


def test_the_plan_keeps_a_shared_reading_in_one_process():
    shares = check_pool.plan([5.0, 30.0, 6.0, 7.0, 1.0], 3, startup=0.0, together=[None, None, "x", "x", "x"])
    owner = {i: p for p, share in enumerate(shares) for i in share}
    assert owner[2] == owner[3] == owner[4]
    share = shares[owner[2]]
    k = share.index(2)
    assert share[k:k + 3] == [2, 3, 4]  # one after another, in their order


@given(st.lists(st.floats(0.0, 100.0), min_size=1, max_size=12), st.integers(1, 4),
       st.lists(st.sampled_from([None, "a", "b"]), min_size=12, max_size=12))
def test_the_plan_takes_each_task_once_and_keeps_each_key_together(costs, processes, keys):
    together = keys[:len(costs)]
    shares = check_pool.plan(costs, processes, together=together)
    assert sorted(i for share in shares for i in share) == list(range(len(costs)))
    for key in ("a", "b"):
        assert len({p for p, share in enumerate(shares) for i in share if together[i] == key}) <= 1
