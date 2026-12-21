"""Tests for `tools/shard_tests.py`: LPT-balanced time sharding, fast filtering,
unmapped file distribution, validation, and CLI behavior."""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tools import shard_tests
from tools.testing import plugin

ROOT = Path(__file__).resolve().parents[1]


def _clean_env(**extra) -> dict[str, str]:
    """Strip any active `--record-deps` environment before spawning a subprocess."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("AICAD_TESTDEPS_")}
    path = [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p and p != str(plugin.SITE)]
    env["PYTHONPATH"] = os.pathsep.join(path)
    return {**env, **extra}


FILE_NAMES = st.from_regex(r"tests/test_[a-z0-9]{1,8}\.py", fullmatch=True)
DURATIONS = st.floats(min_value=0.0, max_value=120.0, allow_nan=False, allow_infinity=False)


@given(
    st.lists(st.tuples(FILE_NAMES, DURATIONS), unique_by=lambda pair: pair[0], max_size=40),
    st.integers(min_value=1, max_value=8),
)
def test_assign_shards_forms_an_exact_partition(weighted, total):
    buckets = shard_tests.assign_shards(weighted, total)
    assert len(buckets) == total
    flattened = [path for bucket in buckets for path in bucket]
    expected = [path for path, _ in weighted]
    assert len(flattened) == len(expected)
    assert len(set(flattened)) == len(expected)
    assert set(flattened) == set(expected)


def test_assign_shards_balances_loads_and_orders_heaviest_first():
    weights = [
        ("tests/cards/test_a.py", 50.0),
        ("tests/test_b.py", 40.0),
        ("tests/cards/test_c.py", 30.0),
        ("tests/mech/test_d.py", 20.0),
        ("tests/mech/test_e.py", 10.0),
        ("tests/cards/test_f.py", 5.0),
        ("tests/test_g.py", 5.0),
        ("tests/mech/test_h.py", 5.0),
    ]
    weight_map = dict(weights)
    buckets = shard_tests.assign_shards(weights, 4)
    loads = [sum(weight_map[path] for path in bucket) for bucket in buckets]
    # Sum is 165 across 4 shards; the single 50.0 item sets the optimal makespan.
    assert sorted(loads, reverse=True) == [50.0, 40.0, 40.0, 35.0]
    for bucket in buckets:
        seen_dirs: list[str] = []
        by_dir: dict[str, list[float]] = {}
        for path in bucket:
            directory = Path(path).parent.as_posix()
            if not seen_dirs or seen_dirs[-1] != directory:
                assert directory not in seen_dirs, f"directory {directory} split across {bucket}"
                seen_dirs.append(directory)
            by_dir.setdefault(directory, []).append(weight_map[path])
        for directory, dir_weights in by_dir.items():
            assert dir_weights == sorted(dir_weights, reverse=True), directory


def test_shard_keeps_conftest_directories_contiguous_for_pytest():
    weights = [
        ("tests/cards/test_nema_wd6.py", 50.0),
        ("tests/test_compare_cli.py", 30.0),
        ("tests/cards/test_card_reply.py", 1.0),
    ]
    [bucket] = shard_tests.assign_shards(weights, 1)
    assert bucket.index("tests/cards/test_nema_wd6.py") + 1 == bucket.index("tests/cards/test_card_reply.py")
    run = subprocess.run(
        [sys.executable, "-m", "pytest", *bucket, "-k", "test_card_reply", "-q"],
        cwd=ROOT,
        env=_clean_env(),
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0, run.stdout + run.stderr


def test_fast_filter_skips_slow_files_but_keeps_and_spreads_unmapped_files():
    files = [
        "tests/test_slow.py",
        "tests/test_fast.py",
        "tests/test_new_1.py",
        "tests/test_new_2.py",
        "tests/test_new_3.py",
        "tests/test_new_4.py",
    ]
    recorded = {
        "tests/test_slow.py": {"seconds": plugin.SLOW_FILE_SECONDS},
        "tests/test_fast.py": {"seconds": 12.5},
    }
    weighted_fast = shard_tests.shard_weights(files, recorded, fast=True)
    names_fast = {path for path, _ in weighted_fast}
    assert "tests/test_slow.py" not in names_fast
    assert "tests/test_fast.py" in names_fast
    for i in range(1, 5):
        assert f"tests/test_new_{i}.py" in names_fast

    weighted_all = shard_tests.shard_weights(files, recorded, fast=False)
    assert "tests/test_slow.py" in {path for path, _ in weighted_all}

    unmapped_only = [(f"tests/test_new_{i}.py", shard_tests.UNKNOWN_SECONDS) for i in range(1, 5)]
    buckets = shard_tests.assign_shards(unmapped_only, 4)
    assert [len(bucket) for bucket in buckets] == [1, 1, 1, 1]


def test_empty_map_distributes_files_evenly():
    files = [f"tests/test_{i:02d}.py" for i in range(10)]
    weighted = shard_tests.shard_weights(files, {}, fast=True)
    buckets = shard_tests.assign_shards(weighted, 3)
    sizes = [len(bucket) for bucket in buckets]
    assert max(sizes) - min(sizes) <= 1
    assert sum(sizes) == 10


@pytest.mark.parametrize(
    ("shard", "total"),
    [(0, 4), (-1, 4), (5, 4), (1, 0), (1, -2)],
)
def test_validation_rejects_invalid_shard_parameters(shard, total):
    with pytest.raises(ValueError):
        shard_tests.select_shard(shard, total, files=["tests/test_a.py"], recorded={})
    if total < 1:
        with pytest.raises(ValueError):
            shard_tests.assign_shards([("tests/test_a.py", 1.0)], total)


def test_cli_lists_valid_shard_and_handles_empty_shard_run(tmp_path):
    deps = tmp_path / "deps.jsonl"
    plugin.save_map(
        {
            "tests/core/test_units.py": {"seconds": 1.0},
            "tests/core/test_pattern.py": {"seconds": 2.0},
            "tests/mech/test_parts.py": {"seconds": plugin.SLOW_FILE_SECONDS},
        },
        deps,
    )
    env = _clean_env(AICAD_TESTDEPS_MAP=str(deps))

    listed = subprocess.run(
        [sys.executable, "tools/shard_tests.py", "--shard", "1", "--total", "2", "--fast"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert listed.returncode == 0, listed.stderr
    lines = [line.strip() for line in listed.stdout.splitlines() if line.strip()]
    assert lines
    assert "tests/mech/test_parts.py" not in lines
    assert all((ROOT / line).is_file() for line in lines)
    assert "shard 1/2:" in listed.stderr

    # With a shard index far past the available file count, ensure empty shard exits 0 cleanly.
    empty_run = subprocess.run(
        [sys.executable, "tools/shard_tests.py", "--shard", "10000", "--total", "10000", "--fast", "--run", "-n", "0"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert empty_run.returncode == 0, empty_run.stdout + empty_run.stderr
    assert "nothing to run" in empty_run.stderr


def test_affected_shards_only_the_test_files_the_change_reaches(monkeypatch, capsys):
    """What CI runs on a pull request: the files `tools/affected_tests.py` picks, slow ones too, spread over shards."""
    from tools import affected_tests

    # files that do not exist: no static imports between them
    files = ["tests/zz/test_a.py", "tests/zz/test_b.py", "tests/zz/test_slow.py"]
    recorded = {
        "tests/zz/test_a.py": {"run": ["src/zz/a.py"], "seconds": 1.0},
        "tests/zz/test_b.py": {"run": ["src/zz/b.py"], "seconds": 2.0},
        "tests/zz/test_slow.py": {"run": ["src/zz/a.py"], "seconds": plugin.SLOW_FILE_SECONDS},
    }
    monkeypatch.setattr(shard_tests, "test_files", lambda: files)
    monkeypatch.setattr(shard_tests, "load_map", lambda: recorded)
    monkeypatch.setattr(affected_tests, "changed_files", lambda base: ["src/zz/a.py"])
    monkeypatch.setattr(affected_tests, "narrowed", lambda changed, base: {})
    picked = []
    for shard in (1, 2):
        assert shard_tests.main(["--shard", str(shard), "--total", "2", "--affected"]) == 0
        picked += capsys.readouterr().out.split()
    assert sorted(picked) == ["tests/zz/test_a.py", "tests/zz/test_slow.py"]


def test_record_out_forwards_custom_output_path(monkeypatch, tmp_path):
    from tools import record_map

    recorded_calls = []

    def fake_record(files, extra, jobs, path=None):
        recorded_calls.append((files, extra, jobs, path))
        return 0

    out_file = tmp_path / "shard-map-1.jsonl"
    monkeypatch.setattr(shard_tests, "test_files", lambda: ["tests/zz/test_a.py"])
    monkeypatch.setattr(shard_tests, "load_map", lambda: {"tests/zz/test_a.py": {"seconds": 1.0}})
    monkeypatch.setattr(record_map, "record", fake_record)

    assert shard_tests.main(["--shard", "1", "--total", "1", "--run", "--record", "--record-out", str(out_file)]) == 0
    assert recorded_calls == [(["tests/zz/test_a.py"], [], os.cpu_count() or 1, out_file)]


def test_test_map_publish_merges_multiple_shards(tmp_path):
    from tools import test_map

    bare = tmp_path / "remote.git"
    work = tmp_path / "work"
    subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
    subprocess.run(["git", "init", str(work)], check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=work, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=work, check=True)
    subprocess.run(["git", "remote", "add", "origin", str(bare)], cwd=work, check=True)
    (work / "tests").mkdir()
    (work / "tests" / "test_a.py").write_text("")
    (work / "tests" / "test_b.py").write_text("")
    subprocess.run(["git", "add", "."], cwd=work, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=work, check=True, capture_output=True)

    shard1 = tmp_path / "shard-map-1.jsonl"
    shard2 = tmp_path / "shard-map-2.jsonl"
    plugin.save_map({"tests/test_a.py": {"seconds": 1.0}}, shard1)
    plugin.save_map({"tests/test_b.py": {"seconds": 2.0}}, shard2)

    test_map.publish(remote="origin", root=work, paths=[shard1, shard2], attempts=1)
    shown = subprocess.run(
        ["git", "show", f"refs/heads/{test_map.BRANCH}:{test_map.NAME}"],
        cwd=bare,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    parsed = tmp_path / "merged.jsonl"
    parsed.write_text(shown, encoding="utf-8")
    assert sorted(plugin.load_map(parsed)) == ["tests/test_a.py", "tests/test_b.py"]
