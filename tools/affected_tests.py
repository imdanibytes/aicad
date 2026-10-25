"""Pick the test files a change can affect, and run them (or list them):

    uv run python tools/affected_tests.py              # list, against master
    uv run python tools/affected_tests.py --run        # run them (pytest -n auto)
    uv run python tools/affected_tests.py --run -- -x -m "not slow"   # extra pytest args
    uv run python tools/affected_tests.py --base HEAD~3 --why
    uv run python tools/affected_tests.py --files src/aicad/kernel/evaluate.py

The change is every path that differs from the merge base with `--base`
(committed, staged, unstaged and untracked), or the `--files` given.

The selection comes from `tests/deps.jsonl`, recorded by a test run with
`--record-deps` (`tools/testing/plugin.py`) and shared through the
`test-map` branch (`tools/test_map.py`; fetched when the checkout has no
map, and with none anywhere every test file is picked): for each test file, which
repository files its tests ran (in the test process and in every subprocess
they started, the build worker among them), read and listed. A test file is
affected when:

- it changed itself, or it has no recorded entry yet (a new test file);
- a file it ran or read changed, or a file one of those imports
  (statically: a module whose code never ran, a table of constants say, is
  still a dependency of the module that imports it), or one of its
  `conftest.py` files;
- a file changed (was added, removed or edited) in a directory it listed.

`pyproject.toml` and `uv.lock` select everything. A changed file no test
depends on (a doc, a plan) is listed, so a surprise stands out.

The map is a record of what ran, not a proof: a change can send a test down
a path it never took when recorded. So it is for the loop while working; the
full suite still runs before every merge, with `--record-deps`, which
refreshes the map, and then `tools/test_map.py publish` (CLAUDE.md).
"""
import argparse
import ast
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.testing.plugin import MAP, load_map  # noqa: E402

SRC = ROOT / "src"
TEST_ROOTS = ("tests/", "evals/tests/")
EVERYTHING = ("pyproject.toml", "uv.lock")  # the environment: any test can change with it


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def changed_files(base: str) -> list[str]:
    """Every path that differs from the merge base with `base`, including
    uncommitted and untracked changes, and deleted paths."""
    merge_base = git("merge-base", base, "HEAD").strip()
    names = set(git("diff", "--name-only", "-z", merge_base).split("\0"))
    names |= set(git("ls-files", "--others", "--exclude-standard", "-z").split("\0"))
    return sorted(n for n in names if n)


def is_test_file(rel: str) -> bool:
    return rel.startswith(TEST_ROOTS) and rel.rsplit("/", 1)[-1].startswith("test_") and rel.endswith(".py")


def test_files() -> list[str]:
    return sorted(p.relative_to(ROOT).as_posix() for root in TEST_ROOTS for p in (ROOT / root).rglob("test_*.py")
                  if "__pycache__" not in p.parts)


class Imports:
    """The repository modules each Python file imports, statically: at the
    top or inside a function, relative or absolute; `from aicad import Part`
    resolves through `aicad._LAZY` to the module `Part` comes from."""

    def __init__(self):
        self.modules: dict[str, str] = {}  # dotted name -> repo-relative file
        # pytest's `pythonpath = ["."]` makes the repo's top-level packages importable too
        for base, top in ((SRC, SRC), (ROOT, ROOT / "tests"), (ROOT, ROOT / "evals"), (ROOT, ROOT / "tools")):
            for path in top.rglob("*.py"):
                if "__pycache__" in path.parts:
                    continue
                dotted = path.relative_to(base).with_suffix("").as_posix().replace("/", ".")
                dotted = dotted.removesuffix(".__init__")
                if all(part.isidentifier() for part in dotted.split(".")):
                    self.modules.setdefault(dotted, path.relative_to(ROOT).as_posix())
        self.lazy = self._lazy_names()
        self._cache: dict[str, set[str]] = {}

    @staticmethod
    def _lazy_names() -> dict[str, str]:
        sys.path.insert(0, str(SRC))
        try:
            import aicad  # its __init__ imports nothing but importlib (PEP 562 names)
            return dict(getattr(aicad, "_LAZY", {}))
        except Exception:
            return {}
        finally:
            sys.path.remove(str(SRC))

    def _file(self, dotted: str) -> str | None:
        while dotted:
            if dotted in self.modules:
                return self.modules[dotted]
            dotted = dotted.rpartition(".")[0]
        return None

    def of(self, rel: str) -> set[str]:
        if rel in self._cache:
            return self._cache[rel]
        out: set[str] = set()
        self._cache[rel] = out
        if not rel.endswith(".py") or not (ROOT / rel).is_file():
            return out
        try:
            tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"), rel)
        except (SyntaxError, UnicodeDecodeError, ValueError):
            return out
        inner = rel.removeprefix("src/").removesuffix(".py").replace("/", ".")
        package = inner.removesuffix(".__init__") if rel.endswith("__init__.py") else inner.rpartition(".")[0]
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    out.add(self._file(alias.name))
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if node.level:
                    parts = package.split(".")
                    parts = parts[: len(parts) - node.level + 1] if node.level > 1 else parts
                    module = ".".join(p for p in (*parts, module) if p)
                out.add(self._file(module))
                for alias in node.names:
                    if f"{module}.{alias.name}" in self.modules:
                        out.add(self.modules[f"{module}.{alias.name}"])
                    elif module == "aicad" and alias.name in self.lazy:
                        out.add(self._file(self.lazy[alias.name]))
        out.discard(None)
        out.discard(rel)
        return out


def conftests(test: str) -> list[str]:
    out, directory = [], Path(test).parent
    while directory != Path("."):
        if (ROOT / directory / "conftest.py").is_file():
            out.append((directory / "conftest.py").as_posix())
        directory = directory.parent
    if (ROOT / "conftest.py").is_file():
        out.append("conftest.py")
    return out


def select(changed: list[str], recorded: dict[str, dict] | None = None, tests: list[str] | None = None):
    """(the affected test files, why each one was picked, the changed files
    no test depends on), among `tests` (default: every test file)."""
    recorded = load_map() if recorded is None else recorded
    tests = test_files() if tests is None else tests
    changed_set = set(changed)
    if changed_set & set(EVERYTHING):
        reason = f"{sorted(changed_set & set(EVERYTHING))[0]} changed: everything"
        return sorted(tests), {t: reason for t in tests}, []
    imports = Imports()
    changed_dirs = defaultdict(list)
    for path in changed:
        changed_dirs[Path(path).parent.as_posix()].append(path)
    why: dict[str, str] = {}
    used: set[str] = set()
    for test in tests:
        entry = recorded.get(test)
        if test in changed_set:
            why[test] = "changed"
            continue
        if entry is None:
            why[test] = f"no recorded dependencies yet ({MAP.relative_to(ROOT)})"
            continue
        reasons = {}
        for kind in ("run", "read"):
            for path in entry.get(kind, ()):
                if path in changed_set:
                    reasons.setdefault(path, f"{kind} {path}")
        for path in {test, *entry.get("run", ())}:
            for dep in imports.of(path):
                if dep in changed_set:
                    reasons.setdefault(dep, f"{path} imports {dep}")
        for conftest in conftests(test):
            if conftest in changed_set:
                reasons.setdefault(conftest, f"under {conftest}")
        for directory in entry.get("list", ()):
            for path in changed_dirs.get(directory, ()):
                reasons.setdefault(path, f"listed {directory}/, where {path} changed")
        if reasons:
            used |= reasons.keys()
            why[test] = "; ".join(reasons[k] for k in sorted(reasons))
    unused = [p for p in changed if p not in used and not is_test_file(p)]
    return sorted(why), why, unused


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    extra: list[str] = []
    if "--" in argv:
        at = argv.index("--")
        argv, extra = argv[:at], argv[at + 1:]
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], epilog=__doc__.split("\n\n", 1)[1],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default="master", help="compare with the merge base with this ref (default master)")
    parser.add_argument("--files", nargs="+", help="these changed paths instead of git's")
    parser.add_argument("--why", action="store_true", help="print why each test file is picked")
    parser.add_argument("--run", action="store_true", help="run the picked test files with pytest")
    parser.add_argument("-n", "--workers", default="auto", help="pytest-xdist workers for --run (default auto; 0: in process)")
    args = parser.parse_args(argv)

    changed = sorted({Path(f).as_posix() for f in args.files}) if args.files else changed_files(args.base)
    if not MAP.exists():
        from tools import test_map
        fetched = test_map.fetch()
        print(f"no {MAP.relative_to(ROOT) if MAP.is_relative_to(ROOT) else MAP}: "
              + ("fetched origin's test-map branch" if fetched else "none on origin either, so every test file is picked"),
              file=sys.stderr)
    recorded = load_map()
    picked, why, unused = select(changed, recorded)
    # a share, not minutes: the recorded times are as slow as the box that recorded them was busy
    seconds = sum(recorded.get(t, {}).get("seconds", 0.0) for t in picked)
    share = seconds / (sum(e.get("seconds", 0.0) for e in recorded.values()) or 1)
    out = sys.stderr if args.run else sys.stdout
    total = len(test_files())
    print(f"{len(changed)} changed file(s): {len(picked)} of {total} test files affected, "
          f"{share:.0%} of the suite's recorded test time", file=sys.stderr)
    for path in unused:
        print(f"  no test depends on {path}", file=sys.stderr)
    for test in picked:
        print(f"{test}  # {why[test]}" if args.why else test, file=out)
    if not args.run:
        return 0
    if not picked:
        print("nothing to run", file=sys.stderr)
        return 0
    command = [sys.executable, "-m", "pytest", *picked, *extra]
    if args.workers != "0":
        command[3:3] = ["-n", args.workers, "--dist", "loadfile"]
    return subprocess.call(command, cwd=ROOT)


if __name__ == "__main__":
    sys.exit(main())
