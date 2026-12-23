"""Split the test suite into time-balanced shards from `tests/deps.jsonl`, using
Longest-Processing-Time-first (LPT) assignment so CI runners finish together:

    uv run python tools/shard_tests.py --shard 1 --total 10 --fast
    uv run python tools/shard_tests.py --shard 1 --total 10 --fast --run -- -m "not slow and not budget" -q
    uv run python tools/shard_tests.py --shard 1 --total 20 --affected --run -- -m "not budget" -q

Each shard keeps every directory subtree contiguous (so pytest 9.x binds nested
`conftest.py` fixtures consistently) while ordering roots, directories, and files
heaviest-first so `pytest -n auto --dist loadfile` starts the longest files first
and packs small files into the tail.
`--affected` shards only the test files `tools/affected_tests.py` picks for the
change against master (what CI runs on a pull request). When `--fast` is set, files recorded at `SLOW_FILE_SECONDS` (60s) or more are skipped up
front (every test in them is already marked `slow` by `tools/testing/plugin.py`). Test files
not yet present in `tests/deps.jsonl` are never dropped: they receive `UNKNOWN_SECONDS`
so they are distributed evenly across shards.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.affected_tests import test_files  # noqa: E402
from tools.testing.plugin import SLOW_FILE_SECONDS, TIERS, exit_code, load_map  # noqa: E402

UNKNOWN_SECONDS = 10.0  # fallback weight for test files not yet recorded in tests/deps.jsonl


def shard_weights(
    files: list[str],
    recorded: dict[str, dict],
    *,
    fast: bool = False,
    slow_file_seconds: float = SLOW_FILE_SECONDS,
    unknown_seconds: float = UNKNOWN_SECONDS,
) -> list[tuple[str, float]]:
    """Pair each test file with its recorded duration (or `unknown_seconds` when unmapped).

    With `fast=True`, omit files recorded at `slow_file_seconds` or above (every test in
    those files is already marked `slow` by the pytest plugin). Unmapped files are kept.
    """
    weighted: list[tuple[str, float]] = []
    for path in files:
        if path in recorded:
            duration = float(recorded[path].get("seconds", 0.0))
            if fast and duration >= slow_file_seconds:
                continue
            weighted.append((path, duration))
        else:
            weighted.append((path, float(unknown_seconds)))
    return weighted


def _root_of(path: str) -> str:
    return path.split("/", 1)[0]


def assign_shards(weighted: list[tuple[str, float]], total: int) -> list[list[str]]:
    """Partition `(path, weight)` pairs across `total` shards with LPT balancing.

    Each returned shard groups files contiguously by root and directory (so pytest
    binds nested `conftest.py` fixtures once) while ordering roots, directories, and
    files heaviest-first (tie-broken by path).
    """
    if total < 1:
        raise ValueError(f"total shards must be >= 1, got {total}")
    loads = [0.0] * total
    counts = [0] * total
    buckets: list[list[str]] = [[] for _ in range(total)]
    weight_by_path = dict(weighted)
    for path, weight in sorted(weighted, key=lambda item: (-item[1], item[0])):
        index = min(range(total), key=lambda i: (loads[i], counts[i], i))
        buckets[index].append(path)
        loads[index] += weight
        counts[index] += 1
    ordered: list[list[str]] = []
    for bucket in buckets:
        root_max: dict[str, float] = {}
        dir_max: dict[str, float] = {}
        for path in bucket:
            weight = weight_by_path[path]
            root = _root_of(path)
            directory = Path(path).parent.as_posix()
            if weight > root_max.get(root, float("-inf")):
                root_max[root] = weight
            if weight > dir_max.get(directory, float("-inf")):
                dir_max[directory] = weight
        ordered.append(
            sorted(
                bucket,
                key=lambda path: (
                    -root_max[_root_of(path)],
                    _root_of(path),
                    -dir_max[Path(path).parent.as_posix()],
                    Path(path).parent.as_posix(),
                    -weight_by_path[path],
                    path,
                ),
            )
        )
    return ordered


def select_shard(
    shard: int,
    total: int,
    *,
    files: list[str] | None = None,
    recorded: dict[str, dict] | None = None,
    fast: bool = False,
) -> tuple[list[str], float, float]:
    """Return `(shard_files, shard_weight, total_weight)` for 1-indexed `shard` of `total`."""
    if total < 1:
        raise ValueError(f"total shards must be >= 1, got {total}")
    if not 1 <= shard <= total:
        raise ValueError(f"shard must be between 1 and {total}, got {shard}")
    all_files = test_files() if files is None else files
    map_data = load_map() if recorded is None else recorded
    weighted = shard_weights(all_files, map_data, fast=fast)
    weight_by_path = dict(weighted)
    buckets = assign_shards(weighted, total)
    picked = buckets[shard - 1]
    shard_weight = sum(weight_by_path[path] for path in picked)
    total_weight = sum(weight_by_path.values())
    return picked, shard_weight, total_weight


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    extra: list[str] = []
    if "--" in argv:
        at = argv.index("--")
        argv, extra = argv[:at], argv[at + 1:]
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[0],
        epilog=__doc__.split("\n\n", 1)[1],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--shard", type=int, required=True, help="1-indexed shard number to select")
    parser.add_argument("--total", type=int, required=True, help="total number of shards (>= 1)")
    parser.add_argument("--fast", action="store_true", help=f"skip files recorded at >= {SLOW_FILE_SECONDS:g}s")
    parser.add_argument("--affected", action="store_true", help="only the test files the change against --base can "
                        "affect (tools/affected_tests.py), slow ones too unless --fast")
    parser.add_argument("--base", default=None, help="with --affected: the branch the change is against (default: the "
                        "newer of master's and origin/master's; last-full: the commit that last passed the full tier)")
    parser.add_argument("--tier", choices=TIERS, help="with --affected: only the picked files of this tier "
                        "(tools/affected_tests.py)")
    parser.add_argument("--run", action="store_true", help="run the selected test files with pytest")
    parser.add_argument("--record", action="store_true", help="with --run: each file in a process of its own with "
                        "--record-deps, the map recorded (tools/record_map.py)")
    parser.add_argument("--record-out", default=None, metavar="PATH",
                        help="with --record: write only this shard's recorded entries to PATH instead of tests/deps.jsonl")
    parser.add_argument("-n", "--workers", default="auto", help="pytest-xdist workers for --run (default auto; 0: in process)")
    args = parser.parse_args(argv)

    all_files = test_files()
    map_data = load_map()
    if args.affected:
        from tools.affected_tests import changed_files, in_tier, narrowed, select

        changed = changed_files(args.base)
        all_files = select(changed, map_data, all_files, changes=narrowed(changed, args.base),
                           examples=args.tier == "full")[0]
        if args.tier:
            all_files = in_tier(all_files, map_data, changed, args.tier)
    weighted = shard_weights(all_files, map_data, fast=args.fast)
    picked, shard_s, total_s = select_shard(args.shard, args.total, files=all_files, recorded=map_data, fast=args.fast)
    share = shard_s / (total_s or 1.0)
    out = sys.stderr if args.run else sys.stdout
    print(
        f"shard {args.shard}/{args.total}: {len(picked)} of {len(weighted)} test files "
        f"({share:.0%} of recorded weight, {shard_s:.1f}s)",
        file=sys.stderr,
    )
    if not args.run:
        for path in picked:
            print(path, file=out)
        return 0
    if not picked:
        print("nothing to run", file=sys.stderr)
        return 0
    if args.record:
        from tools.record_map import record

        workers = os.cpu_count() or 1 if args.workers in ("auto", "0") else int(args.workers)
        if args.record_out:
            return record(picked, extra, workers, path=Path(args.record_out))
        return record(picked, extra, workers)
    command = [sys.executable, "-m", "pytest", *picked, *extra]
    if args.workers != "0":
        command[3:3] = ["-n", args.workers, "--dist", "loadfile"]
    return exit_code(subprocess.call(command, cwd=ROOT))


if __name__ == "__main__":
    sys.exit(main())
