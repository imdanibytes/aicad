"""Pick the test files a change can affect, and run them (or list them):

    uv run python tools/affected_tests.py              # list, against master
    uv run python tools/affected_tests.py --run        # run them (pytest -n auto)
    uv run python tools/affected_tests.py --run -- -x -m "not slow"   # extra pytest args
    uv run python tools/affected_tests.py --base HEAD~3 --why
    uv run python tools/affected_tests.py --files src/aicad/kernel/evaluate.py

The change is every path that differs from the merge base with `--base`
(default: the newer of master's and origin/master's), committed, staged,
unstaged and untracked, or the `--files` given. `--base last-full` is the
commit of master that last passed the full tier (`last_full`): everything
that changed since is dirty.

`--tier` keeps the picked files cheap enough for the moment (`TIERS` in
`tools/testing/plugin.py`): `quick` after an edit, `merge` before a push,
`full` everything affected, the examples too. A test file that changed itself,
or that has no recorded time yet, is kept at every tier; what a tier leaves out
is counted, never dropped silently.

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
- a file changed (was added, removed or edited) in a directory it listed,
  or in a new or emptied directory under it.

A changed module of `src/` affects every test that depends on it, unless
all that changed is code inside functions, plain names it gained or
lost (a function, a class, an import, an entry of `__all__`), or a constant
only its functions read, which then count as changed (`change_of`).
Then it affects a test only where the test ran one of the functions that
changed (the map records, per test file, the functions of `src/` it ran),
or the test, or a file it ran or read, names what came or went (a kit's
`__init__.py` exporting one more class; one the module doesn't export counts
only in a file that refers to the module), or `__all__`, or the test read
the module's text (#35; `--whole` turns this off). A built-in kit's manifest
(`src/aicad/builtin_kits/*.kit`), which every test reads, affects one where the
test, or a file it ran or read, spells a name it gained or lost. Anything else counts
whole, as nothing recorded bounds what it reaches: a class's
own statements or bases, a decorator, a signature, a public docstring, a
method a derived class gained or lost, a module whose map entry predates
function records, a file outside `src/`.

The examples' end-to-end tests (`tests/examples/`: each example built
whole, its golden and its own checks) are not picked by a change to
aicad's own code (`src/`): the unit and area tests cover the code, and
the full tier (nightly) builds the examples the change can reach. A change to an example,
to its test or to another file it ran or read still picks it; `--examples`
lets `src/` pick them too.

`pyproject.toml` and `uv.lock` select everything. A changed file no test
depends on (a doc, a plan) is listed, so a surprise stands out.

The map is a record of what ran, not a proof: a change can send a test down
a path it never took when recorded, and a function whose result an earlier
test file left in a cache ran for that file, not the later one. So CI still
runs every test once a week (CONTRIBUTING.md, "Tiers").
"""
import argparse
import ast
import re
import subprocess
import sys
import tomllib
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.testing.plugin import MAP, TIERS, _rel, exit_code, load_map  # noqa: E402

SRC = ROOT / "src"
TEST_ROOTS = ("tests/",)
EVERYTHING = ("pyproject.toml", "uv.lock")  # the environment: any test can change with it
EXAMPLES = "tests/examples/"  # the examples' end-to-end tests: not picked by a change to aicad's own code
LIBRARY = "src/"
MANIFEST = ".kit"  # a kit's list of the names it owns (`aicad.kit.manifest`)
LAST_FULL = "last-full"  # `--base`: the commit the published map was recorded at (`last_full`)


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def last_full() -> str:
    """The commit of master that last passed the full tier: CI publishes the test map only then, and the map's commit
    names it (`tools/test_map.py`). A run that failed publishes none, so what it left dirty stays dirty."""
    from tools import test_map

    if test_map.fetch_remote() is None:
        raise SystemExit("affected_tests: no test map on origin, so no last full pass: give --base")
    said = git("log", "-1", "--format=%s", test_map.TRACKING)
    found = re.search(r"\bat ([0-9a-f]{7,40})\b", said)
    if found is None:
        raise SystemExit(f"affected_tests: the test map's commit names no commit of master: {said.strip()!r}")
    return found[1]


def merge_base(base: str | None) -> str:
    """The merge base of HEAD with `base`; with none (#35), the newer of the merge bases with `master` and
    `origin/master` (a cloud checkout's local master can lag the branch's base, and an unpushed master can lead
    origin's): the one the other is an ancestor of. `LAST_FULL`: `last_full()`."""
    if base == LAST_FULL:
        base = last_full()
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


@dataclass(frozen=True)
class Change:
    """What a change to a Python module touched, where that bounds the tests it affects (#35): `names`, the functions,
    classes and exports it added or removed, `local`, those only a file that refers to the module can see (its imports,
    its constants, what it defines and doesn't export), and `funcs`, the qualified names of the functions whose code
    changed or went (`C.m`, `f`, as `co_qualname` gives them and the map's `funcs` records them)."""

    names: frozenset = frozenset()
    funcs: frozenset = frozenset()
    local: frozenset = frozenset()


_DEFS = (ast.FunctionDef, ast.AsyncFunctionDef)


def _dunder(name: str) -> bool:
    return name.startswith("__") and name.endswith("__")


def _shown(node, qual: str) -> tuple:
    """What of a function is seen without calling it: its decorators and signature, evaluated at import, and a public
    one's docstring (help pages read it)."""
    public = all(_dunder(part) or not part.startswith("_") for part in f"{qual}{node.name}".split("."))
    return ([ast.dump(x) for x in (*node.decorator_list, node.args, *filter(None, [node.returns]))],
            ast.get_docstring(node) if public else None)


def _parts(body: list, top: bool) -> tuple[list[str], dict, dict[str, str], set[str]]:
    """A module's or a class's body as (the code that runs when it does, in order; its functions and classes by name;
    a module's imported names, each with its source; the names its `__all__` lists)."""
    code, defs, imports, exports = [], {}, {}, set()
    for x in body:
        if isinstance(x, (*_DEFS, ast.ClassDef)) and x.name not in defs:
            defs[x.name] = x
        elif top and isinstance(x, (ast.Import, ast.ImportFrom)) and all(a.name != "*" for a in x.names):
            source = f"{x.level} {x.module}" if isinstance(x, ast.ImportFrom) else ""
            imports |= {(a.asname or a.name): f"{source} {a.name}" for a in x.names}
        elif top and isinstance(x, (ast.Assign, ast.AugAssign)) and isinstance(x.value, (ast.List, ast.Tuple)) and \
                [ast.unparse(t) for t in getattr(x, "targets", None) or [x.target]] == ["__all__"]:
            exports |= {e.value if isinstance(e, ast.Constant) else ast.dump(e) for e in x.value.elts}
        else:
            code.append(ast.dump(x))  # a constant, a class's own statement, a block, a second `def` of one name
    return code, defs, imports, exports


PURE = {"dict", "frozenset", "len", "max", "min", "range", "round", "set", "sorted", "sum", "tuple"}


def _constants(body: list) -> dict[str, str]:
    """A module's constants: each plain name bound once at its top to a value whose making does nothing else (no call
    but `PURE`'s), as its value's dump."""
    found: dict[str, str] = {}
    bound: list[str] = []
    for x in body:
        if not isinstance(x, (ast.Assign, ast.AnnAssign)):
            continue
        targets = x.targets if isinstance(x, ast.Assign) else [x.target]
        bound += [n.id for t in targets for n in ast.walk(t) if isinstance(n, ast.Name)]
        if len(targets) == 1 and isinstance(targets[0], ast.Name) and x.value is not None and all(
                isinstance(c.func, ast.Name) and c.func.id in PURE for c in ast.walk(x.value) if isinstance(c, ast.Call)):
            found[targets[0].id] = ast.dump(x.value)
    return {n: v for n, v in found.items() if bound.count(n) == 1 and not _dunder(n)}


def _without(body: list, names: set) -> tuple[list[str], set | None]:
    """(`_parts`' code of a module without its constants `names`, the qualified names of its functions that read one of
    them), None for the functions where code that runs at import reads one."""
    def binds(x) -> bool:
        targets = x.targets if isinstance(x, ast.Assign) else [x.target] if isinstance(x, ast.AnnAssign) else []
        return len(targets) == 1 and isinstance(targets[0], ast.Name) and targets[0].id in names & constants.keys()

    readers: set[str] = set()

    def free(node, qual: str) -> bool:
        """Whether what of `node` runs at import reads none of `names`; its functions that read one go to `readers`."""
        if isinstance(node, ast.Name):
            return node.id not in names
        if isinstance(node, _DEFS):
            if any(isinstance(n, ast.Name) and n.id in names for x in node.body for n in ast.walk(x)):
                readers.add(qual + node.name)
            return all([free(x, qual) for x in (*node.decorator_list, node.args, *filter(None, [node.returns]))])
        inner = f"{qual}{node.name}." if isinstance(node, ast.ClassDef) else qual
        return all([free(x, inner) for x in ast.iter_child_nodes(node)])

    constants = _constants(body)  # a name this side binds another way stays in its code
    kept = [x for x in body if not binds(x)]
    clear = all([free(x, "") for x in kept])
    return _parts(kept, True)[0], readers if clear else None


def _scope(before: list, after: list, qual: str, derived: bool, names: set, funcs: set, local: set) -> bool:
    """Collect what changed between two bodies (a module's, or a class's under `qual`, `derived` where it has bases)
    into `names`, `funcs` and `local`. Only these bound the tests they affect: other code inside a function, a plain
    name (a function, a class, an import, an export) added or removed, and a module's constant (`_constants`) that
    only its functions read. False for any other."""
    (code, old, old_imports, old_all), (new_code, new, new_imports, new_all) = (
        _parts(body, not qual) for body in (before, after))
    if not qual:
        constants, new_constants = _constants(before), _constants(after)
        changed = {n for n in constants.keys() | new_constants.keys() if constants.get(n) != new_constants.get(n)}
        if changed:
            (code, readers), (new_code, new_readers) = (_without(body, changed) for body in (before, after))
            if readers is None or new_readers is None:
                return False  # read as the module is imported: by a default, a class's body, another constant
            funcs |= readers | new_readers
            local |= changed
    if code != new_code or any(old_imports[n] != new_imports[n] for n in old_imports.keys() & new_imports.keys()):
        return False
    for name in old.keys() & new.keys():
        a, b = old[name], new[name]
        if type(a) is not type(b):
            return False
        if ast.dump(a) == ast.dump(b):
            continue
        if isinstance(a, ast.ClassDef):
            heads = [[ast.dump(x) for x in (*c.decorator_list, *c.bases, *c.keywords)] for c in (a, b)]
            if heads[0] != heads[1] or not _scope(a.body, b.body, f"{qual}{name}.", bool(b.bases), names, funcs, local):
                return False
        elif _shown(a, qual) != _shown(b, qual):
            return False
        else:
            funcs.add(qual + name)  # a test it can affect ran it
    for name in old.keys() ^ new.keys():
        one = old.get(name) or new[name]
        if derived or _dunder(name) or one.decorator_list or getattr(one, "bases", None) or \
                getattr(one, "keywords", None):
            return False  # it may hide a base's, change what Python does with the class, or register itself
        if name in old and not isinstance(one, ast.ClassDef):
            funcs.add(qual + name)
        (names if qual and not qual.startswith("_") else local).add(name)
    moved = old_imports.keys() ^ new_imports.keys()
    read = {n.id for x in after for n in ast.walk(x) if isinstance(n, ast.Name)}
    if not qual and any(n in read and n not in new and n not in new_imports for n in (*moved, *old)):
        return False  # gone, and still read here
    names |= (old_all ^ new_all) | ({"__all__"} if old_all != new_all else set())
    local |= moved
    return True


def change_of(old: str | None, new: str | None) -> Change | None:
    """What a change to a Python module touched (`Change`), or None where that can't bound the tests it affects
    (`_scope`; or the module is new, gone or does not parse): then every test that depends on it is affected."""
    if old is None or new is None:
        return None
    try:
        before, after = ast.parse(old), ast.parse(new)
    except (SyntaxError, ValueError):
        return None
    names: set[str] = set()
    funcs: set[str] = set()
    local: set[str] = set()
    if not _scope(before.body, after.body, "", False, names, funcs, local):
        return None
    return Change(frozenset(names), frozenset(funcs), frozenset(local - names))


def manifest_change(old: str | None, new: str | None) -> Change | None:
    """What a change to a kit's manifest touched: the names it gained or lost, or None where more of it changed."""
    if old is None or new is None:
        return None
    try:
        before, after = tomllib.loads(old), tomllib.loads(new)
    except tomllib.TOMLDecodeError:
        return None
    had, has = ({(what, n) for what, names in m.pop("names", {}).items() for n in names} for m in (before, after))
    return Change(frozenset(n for _, n in had ^ has)) if before == after else None


def narrowed(changed: list[str], base: str | None) -> dict[str, Change]:
    """`change_of` each changed module of `src/` whose change its functions and names bound, against the merge
    base, and `manifest_change` each kit's manifest. Only `src/`: the map records no other file's functions."""
    at = merge_base(base)
    out = {}
    for rel in changed:
        if not rel.startswith(LIBRARY) or not rel.endswith((".py", MANIFEST)) or not (ROOT / rel).is_file():
            continue
        try:
            old = git("show", f"{at}:{rel}")
        except subprocess.CalledProcessError:
            continue
        got = (manifest_change if rel.endswith(MANIFEST) else change_of)(old, (ROOT / rel).read_text(encoding="utf-8"))
        if got is not None:
            out[rel] = got
    return out


class _Texts:
    """Each file's identifier words, read once; `__all__` only where it reads another module's (`READS_ALL`)."""

    def __init__(self):
        self._words: dict[str, frozenset] = {}
        self._spelt: dict[tuple, bool] = {}

    @staticmethod
    def _text(rel: str) -> str:
        try:
            return (ROOT / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return ""

    def spells(self, rel: str, dotted: str) -> bool:
        if (rel, dotted) not in self._spelt:
            self._spelt[rel, dotted] = re.search(rf"\b{re.escape(dotted)}\b", self._text(rel)) is not None
        return self._spelt[rel, dotted]

    def of(self, rel: str) -> frozenset:
        if rel not in self._words:
            text = self._text(rel)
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
        for base, top in ((SRC, SRC), (ROOT, ROOT / "tests"), (ROOT, ROOT / "tools")):
            for path in top.rglob("*.py"):
                if "__pycache__" in path.parts:
                    continue
                dotted = path.relative_to(base).with_suffix("").as_posix().replace("/", ".")
                dotted = dotted.removesuffix(".__init__")
                if all(part.isidentifier() for part in dotted.split(".")):
                    self.modules.setdefault(dotted, path.relative_to(ROOT).as_posix())
        self.lazy = self._lazy_names()
        self._cache: dict[str, tuple[set[str], set[str]]] = {}
        self._closed: dict[str, frozenset] = {}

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
        """The files `rel` imports, at its top or inside a function."""
        return self._read(rel)[0]

    def reached(self, rel: str) -> frozenset:
        """The files `rel` depends on by its imports: every one it imports, and what the ones at its top import at
        theirs in turn, all run as `rel` is imported (behind an import inside a function, the map records what ran)."""
        if rel not in self._closed:
            every, first = self._read(rel)
            found, todo = set(), list(first)
            while todo:
                dep = todo.pop()
                if dep not in found:
                    found.add(dep)
                    todo += self._read(dep)[1]
            self._closed[rel] = frozenset((found | every) - {rel})
        return self._closed[rel]

    def _read(self, rel: str) -> tuple[set[str], set[str]]:
        """What `rel` imports, and what of it runs as `rel` itself is imported."""
        if rel in self._cache:
            return self._cache[rel]
        every: set[str] = set()
        first: set[str] = set()
        self._cache[rel] = every, first
        if not rel.endswith(".py") or not (ROOT / rel).is_file():
            return every, first
        try:
            tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"), rel)
        except (SyntaxError, UnicodeDecodeError, ValueError):
            return every, first
        inner = rel.removeprefix("src/").removesuffix(".py").replace("/", ".")
        package = inner.removesuffix(".__init__") if rel.endswith("__init__.py") else inner.rpartition(".")[0]
        todo = [(tree, True)]
        while todo:
            node, top = todo.pop()
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                found = self._imported(node, package) - {None, rel}
                every |= found
                if top:
                    first |= found
            top = top and not isinstance(node, (*_DEFS, ast.Lambda)) and not _typing_only(node)
            todo += [(child, top) for child in ast.iter_child_nodes(node)]
        return every, first

    def _imported(self, node, package: str) -> set:
        if isinstance(node, ast.Import):
            return {self._file(alias.name) for alias in node.names}
        module = node.module or ""
        if node.level:
            parts = package.split(".")
            parts = parts[: len(parts) - node.level + 1] if node.level > 1 else parts
            module = ".".join(p for p in (*parts, module) if p)
        out = {self._file(module)}
        for alias in node.names:
            if f"{module}.{alias.name}" in self.modules:
                out.add(self.modules[f"{module}.{alias.name}"])
            elif module == "aicad" and alias.name in self.lazy:
                out.add(self._file(self.lazy[alias.name]))
        return out


def _sees(change: Change, dep: str, rel: str, texts, imports: Imports) -> frozenset:
    """The names `rel` uses of those `change` added to, took from or changed in the module `dep`. One of its `local`
    names (`import re`, a constant `STEPS`) also stands in files that mean their own: it is `dep`'s only to a file that
    refers to `dep`, by an import or by its dotted name."""
    if dep.endswith(MANIFEST):  # "rf-beam" is no identifier
        return frozenset(n for n in change.names if texts.spells(rel, n))
    words = texts.of(rel)
    seen = words & (change.names | {"__all__"}) if change.names else frozenset()
    if words & change.local and (dep in imports.of(rel) or texts.spells(rel, _dotted(dep))):
        seen |= words & change.local
    return seen


def _dotted(rel: str) -> str:
    return rel.removeprefix(LIBRARY).removesuffix(".py").removesuffix("/__init__").replace("/", ".")


def in_tier(picked: list[str], recorded: dict[str, dict], changed: list[str], tier: str) -> list[str]:
    """The files of `picked` that `tier` runs: those recorded under its seconds (`TIERS`), and at every tier those that
    changed themselves or have no recorded time (a new test file)."""
    limit = TIERS[tier]
    changed_set = set(changed)
    return [t for t in picked if limit is None or t in changed_set or t not in recorded
            or recorded[t].get("seconds", 0.0) < limit]


def _typing_only(node) -> bool:
    return isinstance(node, ast.If) and "TYPE_CHECKING" in ast.dump(node.test)


def listings(path: str, changed: set[str]) -> list[str]:
    """The directories whose listing a change to `path` changes: its own, and, while every file in a directory changed
    (or none is left: a new directory, or one that went), the one above it."""
    out = []
    for directory in Path(path).parents:
        out.append(directory.as_posix())
        if any(p.is_file() and "__pycache__" not in p.parts and p.relative_to(ROOT).as_posix() not in changed
               for p in (ROOT / directory).rglob("*")):
            break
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
           changes: dict[str, Change] | None = None, examples: bool = False):
    """(the affected test files, why each one was picked, the changed files
    no test depends on), among `tests` (default: every test file). `changes`
    (`narrowed`): a changed file whose change its names and
    functions bound affects a test that depends on it only where the test ran one
    of its `funcs` (its map entry's `funcs`; an entry recorded
    without them counts as running every one), or the test file, or a file
    it ran or read, names one of its `names` (or `__all__`, which lists
    them), or the test read the file itself. A test of the examples' (`tests/examples/`) is not picked by a change
    to aicad's own code (`src/`), only by one to its example, to itself or to the other files it ran or read; the
    unit and area tests cover the code, and the nightly full tier runs the examples whole. `examples`: picked
    by `src/` too, as any other test."""
    changes = changes or {}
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
        for directory in listings(path, changed_set):
            changed_dirs[directory].append(path)
    why: dict[str, str] = {}
    used: set[str] = set()
    for test in tests:
        entry = recorded.get(test)
        if test in changed_set:
            why[test] = "changed"
            continue
        if entry is None:
            why[test] = f"no recorded dependencies yet ({_rel(MAP)})"
            continue
        reasons = {}
        for kind in ("run", "read"):
            for path in entry.get(kind, ()):
                if path in changed_set:
                    reasons.setdefault(path, f"{kind} {path}")
        for path in {test, *entry.get("run", ())}:
            for dep in sorted(changed_set & imports.reached(path)):
                reasons.setdefault(dep, f"{path} imports {dep}")
        for conftest in conftests(test):
            if conftest in changed_set:
                reasons.setdefault(conftest, f"under {conftest}")
        for directory in entry.get("list", ()):
            for path in changed_dirs.get(directory, ()):
                reasons.setdefault(path, f"listed {directory}/, where {path} changed")
        own = None
        for dep in sorted(reasons.keys() & changes.keys()):
            if dep in entry.get("read", ()) and not dep.endswith(MANIFEST):
                continue  # it read the file's text: any change to it counts
            change = changes[dep]
            if change.funcs and "funcs" not in entry:
                continue  # recorded before functions were: it may have run any of them
            ran = change.funcs & set(entry.get("funcs", {}).get(dep, "").split())
            if ran:
                reasons[dep] = f"{reasons[dep]} (ran {sorted(ran)[0]})"
                continue
            if change.names or change.local:
                own = own or [test, *entry.get("run", ()), *entry.get("read", ())]
                hit = next(((f, seen) for f in own if f != dep and f.endswith(".py")
                            and (seen := _sees(change, dep, f, texts, imports))), None)
                if hit is not None:
                    reasons[dep] = f"{reasons[dep]} ({hit[0]} names {sorted(hit[1])[0]})"
                    continue
            del reasons[dep]
        if not examples and test.startswith(EXAMPLES):
            for dep in [d for d in reasons if d.startswith(LIBRARY)]:
                used.add(dep)
                del reasons[dep]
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
                        f"and origin/master's); {LAST_FULL}: the commit that last passed the full tier")
    parser.add_argument("--tier", choices=TIERS, help="keep the picked files under the tier's seconds each: "
                        "quick (after an edit), merge (before a push), full (all of them, the examples too)")
    parser.add_argument("--whole", action="store_true", help="a changed file affects every test depending on it, "
                        "even where only functions or names changed (no narrowing)")
    parser.add_argument("--files", nargs="+", help="these changed paths instead of git's")
    parser.add_argument("--why", action="store_true", help="print why each test file is picked")
    parser.add_argument("--examples", action="store_true", help="a change to src/ picks the examples' tests "
                        "(tests/examples/) it reaches too, as it picks any other test")
    parser.add_argument("--run", action="store_true", help="run the picked test files with pytest")
    parser.add_argument("-n", "--workers", default="auto", help="pytest-xdist workers for --run (default auto; 0: in process)")
    args = parser.parse_args(argv)

    changed = sorted({Path(f).as_posix() for f in args.files}) if args.files else changed_files(args.base)
    if not MAP.exists():
        from tools import test_map
        fetched = test_map.fetch()
        print(f"no {_rel(MAP)}: "
              + ("fetched origin's test-map branch" if fetched else "none on origin either, so every test file is picked"),
              file=sys.stderr)
    recorded = load_map()
    picked, why, unused = select(changed, recorded,
                                 changes=None if args.whole or args.files else narrowed(changed, args.base),
                                 examples=args.examples or args.tier == "full")
    affected = len(picked)
    picked = in_tier(picked, recorded, changed, args.tier) if args.tier else picked
    # a share, not minutes: the recorded times are as slow as the box that recorded them was busy
    seconds = sum(recorded.get(t, {}).get("seconds", 0.0) for t in picked)
    share = seconds / (sum(e.get("seconds", 0.0) for e in recorded.values()) or 1)
    out = sys.stderr if args.run else sys.stdout
    total = len(test_files())
    print(f"{len(changed)} changed file(s): {affected} of {total} test files affected, "
          + (f"{len(picked)} in the {args.tier} tier, " if args.tier else "")
          + f"{share:.0%} of the suite's recorded test time", file=sys.stderr)
    for path in unused:
        print(f"  no test depends on {path}", file=sys.stderr)
    for test in picked:
        print(f"{test}  # {why[test]}" if args.why else test, file=out)
    if not args.run:
        return 0
    if not picked:
        print("nothing to run", file=sys.stderr)
        return 0
    # an example's recorded golden is the full tier's: its file, picked for a change of its own, runs its other tests
    unrecorded = ["-m", "not golden"] if args.tier not in (None, "full") and "-m" not in extra else []
    command = [sys.executable, "-m", "pytest", *picked, *unrecorded, *extra]
    if args.workers != "0":
        command[3:3] = ["-n", args.workers, "--dist", "loadfile"]
    return exit_code(subprocess.call(command, cwd=ROOT))


if __name__ == "__main__":
    sys.exit(main())
