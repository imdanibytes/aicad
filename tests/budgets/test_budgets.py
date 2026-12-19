"""M6c's scale budgets (spec 2026-10-24-aicad-m6c-scale-design.md §9), measured by `tools/budgets.py`.

The fixture (`tests/fixtures/machine_scale`): every measurement a fresh `aicad` subprocess on a copy with empty
caches, the median of 3 runs. Its absolute budgets hold on any machine (cold build <= 90s, warm build after a
one-leaf edit <= 5s, the 3-view render <= 10s, the root inspect <= 9,000 bytes); every measurement fails at 2x
this machine's baseline in `tests/budgets/baselines.json`, and a machine without baselines skips that check
with the numbers printed. The router's cold build and render (regression only) take minutes: they run with
`AICAD_BUDGETS=router`. Inside a parallel run (pytest-xdist) the box is loaded by the other workers, which no
baseline was taken under, so the 2x checks skip there unless `AICAD_BUDGETS` is set: the merge records
theaiserver's baselines once (`uv run python tools/budgets.py --record --router`, committing baselines.json) and
runs `AICAD_BUDGETS=fixture,router uv run pytest tests/budgets -m budget` on its own, after the full suite
(spec §9). A measurement with no baseline for this host (the router's, recorded without `--router`) skips.

    uv run pytest tests/budgets -m budget -s                       # the fixture, numbers printed
    AICAD_BUDGETS=router uv run pytest tests/budgets -m budget -s  # and the router
"""
import json
import os

import pytest

from tools import budgets

ASKED = [name for name in os.environ.get("AICAD_BUDGETS", "").split(",") if name]
ROUTER = "router" in ASKED
PARALLEL = bool(os.environ.get("PYTEST_XDIST_WORKER"))


@pytest.fixture(scope="module")
def fixture_numbers():
    measured = budgets.measure_fixture()
    print(f"\n{budgets.host()} fixture budgets (median of {budgets.FIXTURE_RUNS}):\n"
          + budgets.table(measured, budgets.host_baselines()))
    return measured


def _regression(measured):
    if PARALLEL and not ASKED:
        pytest.skip("a parallel run loads the box: the 2x checks run alone (AICAD_BUDGETS=fixture)")
    baselines = budgets.host_baselines()
    if not any(k in baselines for k in measured):  # none of these recorded (the router's need --record --router)
        pytest.skip(f"no baselines for {budgets.host()} (tools/budgets.py --record --router writes them); "
                    "measured:\n" + budgets.table(measured, {}))
    assert not budgets.regressions(measured, baselines), budgets.regressions(measured, baselines)


@pytest.mark.budget
@pytest.mark.slow
def test_the_fixture_is_within_its_absolute_budgets(fixture_numbers):
    assert set(budgets.ABSOLUTE) <= set(fixture_numbers)
    assert not budgets.over_absolute(fixture_numbers), budgets.over_absolute(fixture_numbers)


@pytest.mark.budget
@pytest.mark.slow
def test_the_fixture_is_within_2x_of_this_machines_baselines(fixture_numbers):
    _regression(fixture_numbers)


@pytest.mark.budget
@pytest.mark.slow
@pytest.mark.skipif(not ROUTER, reason="the router's budgets take minutes: AICAD_BUDGETS=router runs them")
def test_the_router_is_within_2x_of_this_machines_baselines():
    measured = budgets.measure_router()
    print(f"\n{budgets.host()} router budgets:\n" + budgets.table(measured, budgets.host_baselines()))
    _regression(measured)


# the comparison itself, without measuring

def test_a_measurement_over_twice_its_baseline_is_a_regression():
    base = {"fixture.cold_build_s": 10.0, "fixture.inspect_bytes": 4000}
    assert budgets.regressions({"fixture.cold_build_s": 20.0, "fixture.inspect_bytes": 4000}, base) == []
    (line,) = budgets.regressions({"fixture.cold_build_s": 20.5, "fixture.inspect_bytes": 4000}, base)
    assert line.startswith("fixture.cold_build_s: 20.50s > 2 x baseline 10.00s")
    assert budgets.regressions({"router.render_s": 99.0}, base) == []  # no baseline: not a regression


def test_the_absolute_budgets_are_the_specs():
    assert budgets.ABSOLUTE == {"fixture.cold_build_s": 90.0, "fixture.warm_edit_s": 5.0,
                                "fixture.render_s": 10.0, "fixture.inspect_bytes": 9000}
    assert budgets.over_absolute({"fixture.render_s": 10.0, "fixture.inspect_bytes": 9001}) == [
        "fixture.inspect_bytes: 9,001 B > budget 9,000 B"]


def test_record_writes_this_hosts_entry_and_keeps_the_others(tmp_path):
    path = tmp_path / "baselines.json"
    path.write_text(json.dumps({"hosts": {"other": {"values": {"fixture.render_s": 1.0}}}}))
    budgets.record({"fixture.render_s": 2.0}, name="here", path=path)
    budgets.record({"router.render_s": 30.0}, name="here", path=path, note="a test")
    data = budgets.load_baselines(path)
    assert data["hosts"]["other"]["values"] == {"fixture.render_s": 1.0}
    assert data["hosts"]["here"]["values"] == {"fixture.render_s": 2.0, "router.render_s": 30.0}
    assert data["hosts"]["here"]["note"] == "a test"
    assert budgets.host_baselines("here", data) == data["hosts"]["here"]["values"]
    assert budgets.host_baselines("nowhere", data) == {}


def test_the_baselines_file_reads_and_its_hosts_name_only_known_measurements():
    known = set(budgets.ABSOLUTE) | {f"fixture.{k}" for k in ("build_text_bytes", "step_s", "step_bytes")} \
        | {"router.cold_build_s", "router.render_s"}
    for name, entry in budgets.load_baselines()["hosts"].items():
        assert set(entry["values"]) <= known, name


def test_the_one_leaf_edit_matches_the_fixture_once():
    source = (budgets.FIXTURE / "parts" / "machine_scale.py").read_text(encoding="utf-8")
    assert source.count(budgets.EDIT[0]) == 1
