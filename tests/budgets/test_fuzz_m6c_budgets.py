"""Fuzz of M6c's budget comparison (spec §9, `tools/budgets.py`): a measurement is a regression exactly when it
has a baseline and is over 2x it; an absolute budget fails exactly when it is exceeded; recording a host keeps
every other host's entry and merges into its own. No measurement runs here. `ci` and `fuzz` profiles
(`tests/conftest.py`): `--hypothesis-profile=fuzz` for the long run."""
import json
import tempfile
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from tools import budgets

KEYS = sorted(set(budgets.ABSOLUTE) | {"fixture.step_s", "fixture.step_bytes", "router.cold_build_s"})
values = st.floats(0.01, 1e6, allow_nan=False, allow_infinity=False)
readings = st.dictionaries(st.sampled_from(KEYS), values, max_size=len(KEYS))
hosts = st.dictionaries(st.text("abcdefgh-", min_size=1, max_size=8), readings, max_size=4)


@given(readings, readings, st.floats(1.0, 4.0))
def test_a_regression_is_exactly_a_baselined_measurement_over_the_factor(measured, baselines, factor):
    flagged = {line.split(":")[0] for line in budgets.regressions(measured, baselines, factor)}
    assert flagged == {k for k, v in measured.items() if k in baselines and v > factor * baselines[k]}


@given(readings)
def test_an_absolute_budget_fails_exactly_when_exceeded(measured):
    flagged = {line.split(":")[0] for line in budgets.over_absolute(measured)}
    assert flagged == {k for k, v in measured.items() if k in budgets.ABSOLUTE and v > budgets.ABSOLUTE[k]}


@given(hosts, st.text("abcdefgh-", min_size=1, max_size=8), readings)
def test_recording_keeps_the_other_hosts_and_merges_its_own(before, name, measured):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "baselines.json"
        path.write_text(json.dumps({"hosts": {h: {"values": v} for h, v in before.items()}}))
        budgets.record(measured, name=name, path=path)
        after = budgets.load_baselines(path)["hosts"]
    assert set(after) == set(before) | {name}
    for host, entry in after.items():
        expected = {**before.get(host, {}), **measured} if host == name else before[host]
        assert entry["values"] == expected
