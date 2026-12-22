"""Share the test map (`tests/deps.jsonl`) through its own branch, `test-map`,
instead of committing it with the code:

    uv run python tools/test_map.py fetch      # origin's map into tests/deps.jsonl
    uv run python tools/test_map.py publish    # this checkout's map onto origin's test-map branch

The map changes with every recording, so committed with the code it made
every two branches that re-recorded it conflict. Kept out of them, it is a
local file (`.gitignore`) that `--record-deps` writes, and the `test-map`
branch holds the last one published, one file in one commit per publish.
`tools/affected_tests.py` fetches it when the checkout has none; with no map
at all it picks every test file.

`publish` lays this checkout's entries over origin's (a run narrowed by `-k`
or a path recorded only the files it ran), drops the test files this
checkout no longer has, and pushes; when a parallel publish got there first
it fetches again and retries. CI publishes it after every run on master
(each shard its own files), so the branch follows master.
"""
import argparse
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.testing.plugin import MAP, load_map, map_line  # noqa: E402

BRANCH = "test-map"
NAME = "deps.jsonl"  # the one file on the branch
TRACKING = f"refs/aicad/{BRANCH}"  # where a fetch puts it: never a branch anyone works on


def git(*args: str, root: Path = ROOT, input: str | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root, input=input, capture_output=True, text=True, check=check)


def fetch_remote(remote: str = "origin", root: Path = ROOT) -> str | None:
    """The map on `remote`'s test-map branch (its text), or None when there is none or it can't be reached."""
    if git("fetch", "--quiet", "--no-tags", remote, f"+refs/heads/{BRANCH}:{TRACKING}", root=root, check=False).returncode:
        return None
    shown = git("show", f"{TRACKING}:{NAME}", root=root, check=False)
    return shown.stdout if shown.returncode == 0 else None


def fetch(remote: str = "origin", root: Path = ROOT, path: Path = MAP) -> bool:
    text = fetch_remote(remote, root)
    if text is None:
        return False
    path.write_text(text, encoding="utf-8")
    return True


def merged(remote_text: str | None, local: dict[str, dict], root: Path = ROOT) -> dict[str, dict]:
    remote = {}
    if remote_text:
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / NAME).write_text(remote_text, encoding="utf-8")
            remote = load_map(Path(directory) / NAME)
    return {t: e for t, e in {**remote, **local}.items() if (root / t).is_file()}


def publish(remote: str = "origin", root: Path = ROOT, path: Path = MAP, attempts: int = 20,
            paths: list[Path] | None = None) -> str:
    """Push this checkout's map (or the merge of `paths`), laid over the remote's, as a new commit on `remote`'s
    test-map branch; its id."""
    if paths is not None:
        local: dict[str, dict] = {}
        for item in paths:
            local.update(load_map(item))
        if not local:
            listed = ", ".join(str(p) for p in paths)
            raise SystemExit(f"no map entries in {listed}: record one with `pytest --record-deps` first")
    else:
        local = load_map(path)
        if not local:
            raise SystemExit(f"no map at {path}: record one with `pytest --record-deps` first")
    head = git("rev-parse", "--short", "HEAD", root=root).stdout.strip()
    branch = git("rev-parse", "--abbrev-ref", "HEAD", root=root).stdout.strip()
    for _ in range(attempts):
        remote_text = fetch_remote(remote, root)
        tests = merged(remote_text, local, root)
        text = "".join(map_line(t, tests[t]) + "\n" for t in sorted(tests))
        blob = git("hash-object", "-w", "--stdin", root=root, input=text).stdout.strip()
        tree = git("mktree", root=root, input=f"100644 blob {blob}\t{NAME}\n").stdout.strip()
        parent = ["-p", TRACKING] if remote_text is not None else []
        commit = git("commit-tree", tree, *parent, "-m", f"Test map from {branch} at {head} ({len(local)} test files recorded)",
                     root=root).stdout.strip()
        if git("push", "--quiet", remote, f"{commit}:refs/heads/{BRANCH}", root=root, check=False).returncode == 0:
            git("update-ref", TRACKING, commit, root=root)
            return commit
        time.sleep(random.uniform(1, 5))  # CI's shards publish together: let the one that got there first through
    raise SystemExit(f"could not push {remote}'s {BRANCH} branch after {attempts} attempts")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                     epilog=__doc__.split("\n\n", 1)[1], formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("fetch", "publish"))
    parser.add_argument("maps", nargs="*", help="publish: optional shard map files to merge before publishing")
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--optional", action="store_true", help="fetch: having no map to fetch is no failure (a fork's "
                        "CI: with none, every test file is picked)")
    args = parser.parse_args(argv)
    if args.action == "fetch":
        if not fetch(args.remote):
            print(f"no {BRANCH} branch on {args.remote} (or it can't be reached)", file=sys.stderr)
            return 0 if args.optional else 1
        print(f"{os.path.relpath(MAP, ROOT)}: {len(load_map())} test files, from {args.remote}'s {BRANCH} branch")
        return 0
    paths = [Path(m) for m in args.maps] or None
    commit = publish(args.remote, paths=paths)
    label = f"{len(paths)} shard maps" if paths is not None else os.path.relpath(MAP, ROOT)
    print(f"published {label} to {args.remote}'s {BRANCH} branch as {commit[:7]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
