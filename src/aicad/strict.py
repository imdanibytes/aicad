"""`aicad test --strict` (1e Task 9): can each check fail? A part is rebuilt
under ±10% of each of its Length and Angle params, one at a time, and a
check that passed in the build under test and in every rebuild that held
it, with its params covered (each param its call names moved, or, when it
names none, a param of every part in its scope), is warned as
`check-never-fails`: as written it cannot fail, so it guards nothing (a
clearance stated as params compared with params, a margin far from any
limit that matters).

- `perturbations(tree, first=)`: the overrides tried, in order: the params
  the checks name first (`first`), then every other Length and Angle param
  of every part (a pattern's instances share one key,
  `bookshelf.posts.height`), interleaved across the parts, so that a cap
  reaches every part: each part's first param, then each part's second,
  and so on, the parts in tree order (root first, then depth-first); each
  param at `v·0.9` and `v·1.1`, an Angle also at `-v`, a param at 0 at `+1`
  and `-1` of its unit, its values together.
- `check_strict(target, root=, result=)`: one rebuild per perturbation, up
  to `limit`, and the judgement of each check that passed in `result`
  (matched across builds by path, name, source and occurrence). A check
  names the params its call reads through `self` (`_named`); its scope is
  its part and every part under it. It is `fails-sometimes` when it failed
  in a rebuild that built; else `never-fails` when every param it names
  moved in a rebuild that built and held it, or, when it names none, when
  its scope has a perturbable param and every part in it that has one had
  one moved in such a rebuild (`constant` when those params all moved and
  its measured value was there and never changed); else `untested`, saying
  why. The kit's guards (`min_wall`, `no_interference`) are counted, not
  judged. A warning never stops a build or changes `ok`.

Orchestration: it builds through `aicad.project`."""
import ast
import re
from pathlib import Path

from aicad.diagnostics import ERROR, WARNING, Diagnostic
from aicad.errors import _plain

CODE = "check-never-fails"
DEFAULT_REBUILDS = 24  # rebuilds per part file, at most (`--strict-rebuilds N`)
STEP = 0.10  # the fraction each param moves either way

FAILS_SOMETIMES, NEVER_FAILS, UNTESTED = "fails-sometimes", "never-fails", "untested"
KIT_GUARDS = ("min_wall", "no_interference")  # counted as not judged (`kit_guard`)


def _unindexed(path: str) -> str:
    """A pattern instance's path as its pattern's (`bookshelf.posts[2]` -> `bookshelf.posts`): its params are
    the pattern's (`aicad.project._unindexed`'s rule)."""
    return re.sub(r"\[\d+\]", "", path)


def _perturbable(value) -> bool:
    return (isinstance(value, dict) and value.get("unit") in ("mm", "deg")
            and isinstance(value.get("value"), (int, float)))


def _params(tree: dict) -> dict[str, list[tuple[str, float, str]]]:
    """`part -> [(param key, value, unit)]`: each part's perturbable params, a part pattern's instances as one
    part (`bookshelf.posts`), the parts in tree order (root first, then depth-first), each key once."""
    out: dict[str, list[tuple[str, float, str]]] = {}

    def walk(node: dict) -> None:
        part = _unindexed(node["path"])
        params = out.setdefault(part, [])
        for name, value in (node.get("params") or {}).items():
            key = f"{part}.{name}"
            if _perturbable(value) and all(key != k for k, _, _ in params):
                params.append((key, float(value["value"]), value["unit"]))
        for child in node.get("children") or ():
            walk(child)

    if tree:
        walk(tree)
    return out


def perturbations(tree: dict, first=()) -> list[tuple[str, str, str]]:
    """`(override key, value text, param key)` for each perturbation, in the order tried: the params keyed in
    `first` (those the checks name, `check_strict`), in that order, then the rest interleaved across the parts
    that have any (each part's first param, then each part's second, ..., parts in tree order), each param's
    values together, so a cap reaches what the checks read, then is spread over the parts rather than spent on
    the root's. A key in `first` that is no perturbable param is skipped."""
    parts = [params for params in _params(tree).values() if params]
    every = {key: (key, v, unit) for params in parts for key, v, unit in params}
    order = [every[key] for key in dict.fromkeys(first) if key in every]
    named = {key for key, _, _ in order}
    for i in range(max(map(len, parts), default=0)):
        order += [params[i] for params in parts if i < len(params) and params[i][0] not in named]
    out = []
    for key, v, unit in order:
        values = [v * (1 - STEP), v * (1 + STEP)] if v else [1.0, -1.0]
        if unit == "deg" and v:
            values.append(-v)
        out.extend((key, f"{x:.6g}{unit}", key) for x in values)
    return out


CHECK_CALLS = ("check", "gap", "fits", "min_wall", "max_overhang", "no_interference")


def _parsed(path: str):
    """`path`'s module, parsed (`ast`), or None when it cannot be read or parsed."""
    try:
        return ast.parse(Path(path).read_text(encoding="utf-8"), filename=path)
    except (OSError, SyntaxError, ValueError, UnicodeDecodeError):
        return None


def _named(source, owner: str, keys, files: dict) -> list[str]:
    """The param keys a check's own call names: every attribute chain rooted at `self` in the call at `source`
    (`<file>:<line>`; the `check(...)`, `gap(...)` ... call spanning that line, else the yielded call; none when
    several check calls span it), joined to
    the owner's path (`controller_box` + `self.pcb.hole_d` -> `controller_box.pcb.hole_d`), indices stripped, in
    the order they appear, each once, and only those in `keys` (the perturbable params). A source that cannot be
    read or parsed, or a line with no such call, names nothing. `files` caches each file's parsed tree."""
    if not isinstance(source, str):
        return []
    path, _, line = source.rpartition(":")
    if not path or not line.isdigit():
        return []
    if path not in files:
        files[path] = _parsed(path)
    if files[path] is None:
        return []
    line = int(line)
    spans = [n for n in ast.walk(files[path]) if isinstance(n, ast.Call) and n.lineno <= line <= (n.end_lineno or 0)]
    calls = [n for n in spans if (getattr(n.func, "id", None) or getattr(n.func, "attr", None)) in CHECK_CALLS]
    if len(calls) > 1:
        return []  # one line, several checks: which names are whose is unknown, and the wrong ones could pass
    if not calls:
        yielded = {id(n.value) for n in ast.walk(files[path]) if isinstance(n, ast.Yield)}
        calls = [n for n in spans if id(n) in yielded]
    if not calls:
        return []
    call = max(calls, key=lambda n: (n.end_lineno - n.lineno, n.end_col_offset - n.col_offset))  # the outermost
    found = []
    for node in sorted((n for n in ast.walk(call) if isinstance(n, ast.Attribute)),
                       key=lambda n: (n.lineno, n.col_offset, -(n.end_col_offset or 0))):
        chain, at = [node.attr], node.value
        while isinstance(at, (ast.Attribute, ast.Subscript)):
            if isinstance(at, ast.Attribute):
                chain.append(at.attr)
            at = at.value
        if isinstance(at, ast.Name) and at.id == "self":
            key = _unindexed(f"{owner}.{'.'.join(reversed(chain))}")
            if key in keys and key not in found:
                found.append(key)
    return found


def kit_guard(name: str) -> bool:
    """Whether a check is one of the kit's guards, `min_wall` or `no_interference`, by its name: equal, or
    followed by a space or a `(` (`min_wall on lip`, `no_interference(lid, case)`). A guard of a limit the
    profile or the layout sets is not judged: a 2mm wall over a 1.2mm floor at ±10%, or two parts well apart, is
    no defect."""
    return any(name == prefix or name.startswith((prefix + " ", prefix + "("))
               for prefix in KIT_GUARDS)


def _scope(tree: dict, path: str) -> list[str]:
    """The parts (unindexed, in tree order, each once) of the part at `path` and every part under it; the whole
    tree when no part has that path."""
    def find(node: dict) -> dict | None:
        if node.get("path") == path:
            return node
        for child in node.get("children") or ():
            found = find(child)
            if found is not None:
                return found
        return None

    def walk(node: dict, out: list[str]) -> list[str]:
        out.append(_unindexed(node["path"]))
        for child in node.get("children") or ():
            walk(child, out)
        return out

    if not tree:
        return []
    return list(dict.fromkeys(walk(find(tree) or tree, [])))


def _keyed(checks) -> dict:
    """`(path, name, source, occurrence) -> CheckResult`: a check declared twice alike (in a loop) is told
    apart by its occurrence."""
    out, counts = {}, {}
    for check in checks:
        base = (check.path, check.name, check.source)
        counts[base] = counts.get(base, -1) + 1
        out[(*base, counts[base])] = check
    return out


def _built(result) -> bool:
    """Whether a rebuild built: geometry, and no error it did not allow."""
    return result.built is not None and not any(
        d.level == ERROR and d.suppressed_reason is None for d in result.diagnostics)


def _message(check, n: int, keys: list[str], constant: bool) -> str:
    if constant:
        return (f"{check.path}: check '{check.name}' passed under all {n} perturbations and its measured value never "
                "changed: it reads no param (does it compare a param with itself?); compare the model with a number "
                "the user gave, or with a measure")
    return (f"{check.path}: check '{check.name}' passed under all {n} perturbations (±10% of {', '.join(keys)}): it "
            "cannot fail as written; tighten it to the limit that matters, or say why it has that margin")


def check_strict(target: str, *, root, result, cache=None, limit: int = DEFAULT_REBUILDS) -> dict:
    """Rebuild `target` (under `root`) once per perturbation of `result`'s tree, up to `limit` rebuilds, and
    judge each check that passed in `result` (the build under test), the kit's guards counted in `not_judged`:

    `{"rebuilds", "limit", "perturbed": [label], "not_perturbed": [param key], "unbuilt": [label], "not_judged",
    "checks": [{"name", "path", "source", "status", "constant", "uncovered": [part], "reason", "failed_under":
    [label]}],
    "diagnostics": [Diagnostic.to_dict()]}`, a label being the override as `-o` takes it (`plate.width=36mm`),
    a part unindexed (`bookshelf.posts`). A result with no check to judge is not rebuilt. `on_test_file`, when
    set, is called with `target` before each rebuild, so the CLI's time limit bounds each one.

    The params the checks name (`_named`) are perturbed first: round-robin over the checks in check order, each
    check's in the order they appear, each param once; then the rest (`perturbations`).

    The judgement: `fails-sometimes` when it failed in a rebuild that built (whatever the coverage). Else, for a
    check that names a perturbable param, `never-fails` (a `check-never-fails` warning) when every param it names
    moved in a rebuild that built and held it, else `untested`: `no rebuild that built held it: <keys>` for the
    named params tried but never in a rebuild that built and held it, then `not perturbed: <keys>` for those
    the cap never reached, joined by `; `. For a check that names
    none, its scope (`_scope`) rules: `never-fails` when its scope has a perturbable param, at least one rebuild
    that built held it, and every part in its scope that has a perturbable param had one of them moved in such a
    rebuild; else `untested`, `reason` saying why (`no param in its scope`, `no rebuild that built held it`, `not
    covered: <parts>`) and `uncovered` naming the parts in its scope not covered. `constant` (a never-fails check
    only) when every param it names (or, naming none, every perturbable param in its scope) moved in a rebuild
    that built and held it, and its measured value was there in the original and in every such rebuild and never
    changed."""
    from aicad.actions import on_test_file
    from aicad.project import build_file

    passed = {ident: c for ident, c in _keyed(result.checks).items() if c.passed}
    original = {ident: c for ident, c in passed.items() if not kit_guard(c.name)}
    tree = result.tree or {}
    params = {part: {key for key, _, _ in found} for part, found in _params(tree).items()}
    perturbable = {key for found in params.values() for key in found}
    files: dict = {}
    names = {ident: _named(c.source, c.path, perturbable, files) for ident, c in original.items()}
    first = [found[i] for i in range(max(map(len, names.values()), default=0))
             for found in names.values() if i < len(found)]
    tried = perturbations(tree, first=first) if original else []
    keys = list(dict.fromkeys(key for _, _, key in tried))
    runs = []  # (label, param key, keyed checks or None when it did not build)
    hook = on_test_file.get()
    for override, text, key in tried[:limit]:
        if hook is not None:
            hook(target)
        rebuilt = build_file(target, overrides={override: text}, root=root, cache=cache)
        runs.append((f"{override}={text}", key, _keyed(rebuilt.checks) if _built(rebuilt) else None))
    reached = {key for _, key, _ in runs}
    checks, diagnostics = [], []
    for ident, check in original.items():
        held = [(label, key, keyed[ident]) for label, key, keyed in runs if keyed is not None and ident in keyed]
        failed_under = [label for label, _, found in held if not found.passed]
        moved = list(dict.fromkeys(key for _, key, _ in held))
        scope = [part for part in _scope(tree, check.path) if params.get(part)]  # the parts with a param
        named = names[ident]
        unheld = [key for key in named if key in reached and key not in moved]  # tried, but never held it
        untried = [key for key in named if key not in reached]
        uncovered = [] if named else [part for part in scope if not params[part] & set(moved)]
        constant, reason = False, None
        if failed_under:
            status, uncovered = FAILS_SOMETIMES, []
        elif unheld or untried:
            status = UNTESTED
            reason = "; ".join([*([f"no rebuild that built held it: {', '.join(unheld)}"] if unheld else []),
                                *([f"not perturbed: {', '.join(untried)}"] if untried else [])])
        elif named:
            status = NEVER_FAILS
        elif not scope:
            status, reason = UNTESTED, "no param in its scope"
        elif not held:
            status, reason = UNTESTED, "no rebuild that built held it"
        elif uncovered:
            status, reason = UNTESTED, f"not covered: {', '.join(uncovered)}"
        else:
            status = NEVER_FAILS
        if status == NEVER_FAILS:
            measured = _plain(check.measured)
            # every param it names moved (true of a never-fails one), or, naming none, every param in its scope
            every = bool(named) or set().union(*(params[part] for part in scope)) <= set(moved)
            constant = every and check.measured is not None and all(
                found.measured is not None and _plain(found.measured) == measured for *_, found in held)
            diagnostics.append(Diagnostic(WARNING, CODE, check.path, _message(check, len(held), moved, constant),
                                          source=check.source))
        checks.append({"name": check.name, "path": check.path, "source": check.source, "status": status,
                       "constant": constant, "uncovered": uncovered, "reason": reason, "failed_under": failed_under})
    return {"rebuilds": len(runs), "limit": limit, "perturbed": [label for label, _, _ in runs],
            "not_perturbed": [key for key in keys if key not in reached],
            "unbuilt": [label for label, _, keyed in runs if keyed is None],
            "not_judged": len(passed) - len(original),
            "checks": checks, "diagnostics": [d.to_dict() for d in diagnostics]}
