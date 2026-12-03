"""Pick the test files a change can affect, and run them (or list them):

    uv run python tools/affected_tests.py              # list, against master
    uv run python tools/affected_tests.py --run        # run them (pytest -n auto)
    uv run python tools/affected_tests.py --run -- -x -m "not slow"   # extra pytest args
    uv run python tools/affected_tests.py --base HEAD~3 --why
    uv run python tools/affected_tests.py --files src/aicad/kernel/evaluate.py

The change is every path that differs from the merge base with `--base`
(default: the newer of master's and origin/master's), committed, staged,
unstaged and untracked, or the `--files` given.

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

A changed module whose change only adds, removes or edits top-level
bindings (a kit's `__init__.py` exporting one more class) affects a test
that depends on it only where the test, or a file it ran or read, names a
binding that changed, or `__all__` (#35; `--whole` turns this off).

`pyproject.toml` and `uv.lock` select everything. A changed file no test
depends on (a doc, a plan) is listed, so a surprise stands out.

The map is a record of what ran, not a proof: a change can send a test down
a path it never took when recorded. So it is for the loop while working; the
full suite still runs before every merge, with `--record-deps`, which
refreshes the map, and then `tools/test_map.py publish` (CLAUDE.md).
"""
import argparse
import ast
import difflib
import re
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


def merge_base(base: str | None) -> str:
    """The merge base of HEAD with `base`; with none (#35), the newer of the merge bases with `master` and
    `origin/master` (a cloud checkout's local master can lag the branch's base, and an unpushed master can lead
    origin's): the one the other is an ancestor of."""
    if base is not None:
        return git("merge-base", base, "HEAD").strip()
    found = []
    for ref in ("master", "origin/master"):
        try:
            found.append(git("merge-base", ref, "HEAD").strip())
        except subprocess.CalledProcessError:
            continue
    if not found:
        raise SystemExit("affected_tests: neither master nor origin/master is here: give --base")
    newest = found[0]
    for other in found[1:]:
        if subprocess.run(["git", "merge-base", "--is-ancestor", newest, other], cwd=ROOT).returncode == 0:
            newest = other
    return newest


def changed_files(base: str | None) -> list[str]:
    """Every path that differs from the merge base (`merge_base`), including
    uncommitted and untracked changes, and deleted paths."""
    names = set(git("diff", "--name-only", "-z", merge_base(base)).split("\0"))
    names |= set(git("ls-files", "--others", "--exclude-standard", "-z").split("\0"))
    return sorted(n for n in names if n)


def _binds(stmt) -> list[str] | None:
    """The names a top-level statement binds when it only binds names (an import, `X = ...`, `X: T = ...`), else
    None (a function, a class, an expression, a block: code that does something)."""
    if isinstance(stmt, (ast.Import, ast.ImportFrom)):
        return [(a.asname or a.name).partition(".")[0] for a in stmt.names]
    if isinstance(stmt, ast.Assign) and all(isinstance(t, ast.Name) for t in stmt.targets):
        return [t.id for t in stmt.targets]
    if isinstance(stmt, (ast.AnnAssign, ast.AugAssign)) and isinstance(stmt.target, ast.Name):
        return [stmt.target.id]
    return None


def _words(node) -> set[str]:
    """The names and the identifier-like strings a statement holds: `__all__`'s entries, a lazy table's keys."""
    out = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            out.add(n.id)
        elif isinstance(n, ast.alias):
            out.add((n.asname or n.name).partition(".")[0])
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.isidentifier():
            out.add(n.value)
    return out


def changed_names(old: str | None, new: str | None) -> set[str] | None:
    """#35: the names a change to a Python module touches, when it only adds, removes or edits top-level bindings
    (an `__init__.py` exporting a new class: `from .slide import LinkSlide`, `__all__` gaining "LinkSlide"), else
    None (its code changed, or it is new, gone or does not parse: every test that depends on it is affected). The
    names are those the changed bindings bind and the names and identifier strings that differ between them."""
    if old is None or new is None:
        return None
    try:
        before, after = ast.parse(old), ast.parse(new)
    except (SyntaxError, ValueError):
        return None

    def keyed(tree):
        return [(("bind" if _binds(stmt) is not None else "code"), ast.dump(stmt)) for stmt in tree.body]

    a, b = keyed(before), keyed(after)
    gone, came = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if any(kind == "code" for kind, _ in (*a[i1:i2], *b[j1:j2])):  # code changed, or bindings moved past it
            return None
        gone += before.body[i1:i2]
        came += after.body[j1:j2]
    names: set[str] = set()
    for stmt in (*gone, *came):
        names |= set(_binds(stmt))
    old_words = set().union(*(_words(s) for s in gone)) if gone else set()
    new_words = set().union(*(_words(s) for s in came)) if came else set()
    return names | (old_words ^ new_words)


def narrowed(changed: list[str], base: str | None) -> dict[str, set[str]]:
    """`changed_names` of each changed Python file whose change only touches bindings, against the merge base."""
    at = merge_base(base)
    out = {}
    for rel in changed:
        if not rel.endswith(".py") or is_test_file(rel) or not (ROOT / rel).is_file():
            continue
        try:
            old = git("show", f"{at}:{rel}")
        except subprocess.CalledProcessError:
            continue
        got = changed_names(old, (ROOT / rel).read_text(encoding="utf-8"))
        if got is not None:
            out[rel] = got
    return out


class _Texts:
    """Each file's identifier words, read once; `__all__` only where it reads another module's (`READS_ALL`)."""

    def __init__(self):
        self._words: dict[str, frozenset] = {}

    def of(self, rel: str) -> frozenset:
        if rel not in self._words:
            try:
                text = (ROOT / rel).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                text = ""
            words = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text)) - {"__all__"}
            if READS_ALL.search(text):  # a module's own `__all__ = [...]` lists; only a reader of one counts
                words.add("__all__")
            self._words[rel] = frozenset(words)
        return self._words[rel]


READS_ALL = re.compile(r"""\.__all__|["']__all__["']""")  # `kit.__all__`, `getattr(module, "__all__")`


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


def select(changed: list[str], recorded: dict[str, dict] | None = None, tests: list[str] | None = None,
           names: dict[str, set[str]] | None = None):
    """(the affected test files, why each one was picked, the changed files
    no test depends on), among `tests` (default: every test file). `names`
    (#35, `narrowed`): a changed file that only re-binds these names affects
    a test that depends on it only where the test file, or a file it ran or
    read, names one of them (or `__all__`, which lists them)."""
    names = names or {}
    texts = _Texts()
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
        if reasons.keys() & names.keys():
            own = [test, *entry.get("run", ()), *entry.get("read", ())]
            for dep in reasons.keys() & names.keys():
                wanted = names[dep] | {"__all__"}
                hit = next((f for f in own if f != dep and f.endswith(".py") and texts.of(f) & wanted), None)
                if hit is None:
                    del reasons[dep]
                else:
                    word = sorted(texts.of(hit) & wanted)[0]
                    reasons[dep] = f"{reasons[dep]} ({hit} names {word})"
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
    parser.add_argument("--base", help="compare with the merge base with this ref (default: the newer of master's "
                        "and origin/master's)")
    parser.add_argument("--whole", action="store_true", help="a changed file affects every test depending on it, "
                        "even where only its bindings changed (no narrowing by name)")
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
    picked, why, unused = select(changed, recorded,
                                 names=None if args.whole or args.files else narrowed(changed, args.base))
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
