"""Open core O2 (spec §4.3, §5 row O2): no process is named in the core outside its kit. A ratchet over `src/aicad`
outside `aicad.kits` (and the skills' example projects, which are projects: they name their process as `examples/`
do), checked against the live registry (`aicad.process.processes()`: every kind a registered kit declares; the core's
`none` is the core's own):

- **a kind as a string**, where the code reads it as a process (a bare `"cut"`, `"sheet"` or `"turn"` is a boolean, a
  drawing's sheet or a placement's turn far more often, so a string is counted only in these places):
  - compared (`==`, `!=`, `in`) with, or matched (`match ...: case "cnc":`) on, an expression that says `process`
    (`process_of(part, p).value == "cnc"`, `resolved.process in ("turn", "gear")`, `m.process("pilot") == "fdm"`) or
    a name bound from one in the same function or module (`kind = process_of(p, q).value; kind == "cnc"`,
    `own = processes()[k]; own.kind == "cnc"`), or from a `.kind` (`kind = made.kind`); a module constant whose value
    is a kind (`CNC = "cnc"`) compared so counts as its kind;
  - the default of a parameter, the value of a keyword argument or of a `"process"` dict entry or item, whose name
    says `process` (`process: str = "fdm"`, `{"process": "cnc"}`);
  - the key of a subscript or `.get()` of an expression that says `process` (`processes()["sheet"]`);
  - a table of kinds: a module- or class-level dict keyed only by kinds, or a tuple, list or set of kinds alone
    (`_READERS = {"cnc": ..., "cast": ...}`, `LAYERED = ("fdm",)`).
- **a module path into a process's kit**: an import of, or a string naming, a module of a kit that declares a process
  (`aicad.kits.machining.cnc_rules`, `aicad.kits.wood`, `from aicad.kits import machining`, a relative import resolved
  against the module), or of the old `aicad.processes`.

A process's own code reaches the core through its `Process` hooks (`aicad.process.Process`), so none of these is needed
outside its kit. What is left is recorded here with its count and why, exactly: one that rises fails (go through a
hook, or move the code into the kit); one that falls fails too, so the ratchet is lowered with it. Most of what is left
is O3's (spec §5): `profile.py`'s settings readers and their help, the `"fdm"` defaults of `hole/` and `thread/`,
`cables.clip_rules`, `supply` and `process.shop_of`, which O3's settings classes and `process=` keyword replace."""
import ast
import re

import pytest

from tests.architecture.source import _resolve, modules

O3 = "O3"  # what O3's settings sections and required `process=` (spec §4.3, §4.4) remove

# (module, kind): (count, why it stays)
LITERALS = {
    # O3: the profile's flat settings, read and checked per process section (`[cnc]`, `[cast]`, ...), its FDM fields
    ("aicad.profile", "fdm"): (3, f"{O3}: the default process, fdm when [fdm] or [printer] is given; [fdm]'s old "
                                  f"name [printer] among the sections, and [fdm] read apart from the other readers"),
    ("aicad.profile", "sls"): (1, f"{O3}: the [sls] section's reader"),
    ("aicad.profile", "cnc"): (3, f"{O3}: the [cnc] section's reader and check, and [fits] gear_backlash's cnc default"),
    ("aicad.profile", "cast"): (2, f"{O3}: the [cast] section's reader and check"),
    ("aicad.profile", "mould"): (2, f"{O3}: the [mould] section's reader and check"),
    ("aicad.profile", "sheet"): (2, f"{O3}: the [sheet] section's reader and check"),
    ("aicad.profile", "cut"): (2, f"{O3}: the [cut] section's reader and check"),
    ("aicad.profile", "wood"): (2, f"{O3}: the [wood] section's reader and check"),
    ("aicad.profile", "timber"): (2, f"{O3}: the [timber] section's reader and check"),
    ("aicad.profile", "board"): (2, f"{O3}: the [board] section's reader and check"),
    ("aicad.profile", "sewn"): (2, f"{O3}: the [sewn] section's reader and check"),
    # O3: a hole's and a thread's FDM sizes (teardrops, bridges, clearance), `process=` defaulting to "fdm"
    ("aicad.hole.spec", "fdm"): (2, f"{O3}: HoleSpec.explain's default process and its FDM sizes"),
    ("aicad.hole.kernel.holes", "fdm"): (4, f"{O3}: a hole's teardrop and bridge, FDM's alone"),
    ("aicad.hole.kernel.hole_checks", "fdm"): (1, f"{O3}: the [fdm] min_wall a hole's wall is held to"),
    ("aicad.hole.kernel.hole_edge", "fdm"): (2, f"{O3}: a hole resolved as FDM cuts it, its teardrop's point"),
    ("aicad.thread.spec", "fdm"): (5, f"{O3}: a thread's clearance, form and profile, process= defaulting to fdm"),
    ("aicad.thread.kernel.thread_checks", "fdm"): (2, f"{O3}: a printed thread's clearance between two parts"),
    ("aicad._build", "fdm"): (1, f"{O3}: the hint to give a printed part's bare holes a spec (FDM's sizes)"),
    ("aicad.cards.nema_motor", "fdm"): (1, f"{O3}: the motor card's pilot holes, sized for a printed part"),
    ("aicad.kernel.members", "fdm"): (1, f"{O3}: a printed member's section reduced by [fdm] walls and infill"),
    # O3: the FDM lints and their process, the core's until the fdm kit takes its settings (spec §5 row O3)
    ("aicad.lints", "fdm"): (1, f"{O3}: the printing lints' process (thin-wall, potential-overhang, ...)"),
    ("aicad.kernel.port_lints", "fdm"): (1, f"{O3}: load-across-layers' process (printed in layers)"),
    # not a process: a table of words that happens to be a kind alone
    ("aicad._build", "gear"): (1, "WEAK_GEAR_WORDS: the gear card's search keyword, a word, not the process"),
}

# (module, kit package): (count, why it stays)
PATHS = {
    ("aicad.profile", "aicad.kits.machining"): (1, f"{O3}: [cnc] shop's check (cnc_rules.shop_problem)"),
    ("aicad.profile", "aicad.kits.cut"): (1, f"{O3}: [cut] method's check (cut_rules.METHODS)"),
    ("aicad.profile", "aicad.kits.wood"): (1, f"{O3}: [wood]'s check (wood_rules.QUARTERS)"),
    ("aicad.process", "aicad.kits.machining"): (1, f"{O3}: process.shop_of's check (cnc_rules.shop_problem)"),
    ("aicad.supply", "aicad.kits.machining"): (1, f"{O3}: the supply's material families (cnc_rules.METALS, WOODS)"),
    ("aicad.cables.clip_rules", "aicad.kits.machining"): (1, f"{O3}: a clip's host wall (cnc_rules.WALLS, tap relief)"),
    ("aicad.help_pages", "aicad.kits.cast"): (1, f"{O3}: aicad help project's [cast] section, its rules' source"),
    ("aicad.help_pages", "aicad.kits.mould"): (2, f"{O3}: aicad help project's [mould] section and its Mould"),
    ("aicad.help_pages", "aicad.kits.sheet"): (2, f"{O3}: aicad help project's [sheet] section and its punches"),
    ("aicad.help_pages", "aicad.kits.cut"): (1, f"{O3}: aicad help project's [cut] section, its rules' source"),
    ("aicad.help_pages", "aicad.kits.sewn"): (1, f"{O3}: aicad help project's [sewn] section"),
    ("aicad.help_pages", "aicad.kits.framing"): (2, f"{O3}: aicad help project's [timber] and [board] sections"),
    ("aicad.help_pages", "aicad.kits.wood"): (1, f"{O3}: aicad help project's [wood] section, its rules' source"),
    # not the process: a kit's other names, which the core reaches for
    ("aicad.kernel.measure.run", "aicad.kits.fdm"): (1, "fdm.split's seams bring their screw_fits (the fdm kit's "
                                                        "split, not its process)"),
    ("aicad.structure.holds", "aicad.kits.fdm"): (1, "an fdm.split stands for its pieces in a holds() path"),
    ("aicad.kernel.build_order", "aicad.kits.composite"): (1, "a glue-up of wound plies is worded \"wound and cured "
                                                              "as one\" (the composite kit's joints)"),
    ("aicad.kernel.build_order", "aicad.kits.weld"): (1, "a weldment is its children welded into one connected set "
                                                         "(the weld kit's joints_of, not its process)"),
    ("aicad.reference", "aicad.kits.wood"): (1, "the reference's kit section: the wood kit its worked example"),
}

FIELDS = re.compile(r"process", re.I)


def _registry() -> tuple[set, tuple]:
    """`(kinds, kit packages)`: every process kind a registered kit declares, and the packages of those kits."""
    from aicad import kit as registry
    from aicad.process import CORE, processes

    every = processes()
    kinds = {k for k in every if k not in CORE}
    packages = tuple(sorted({k.module for k in registry.KITS.values() if k.processes}))
    return kinds, packages


def _core(name: str) -> bool:
    if name == "aicad.kits" or name.startswith("aicad.kits."):
        return False
    return not (name.startswith("aicad.skills.") and ".example" in name)  # a skill's example project


def _docstrings(tree) -> set:
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and \
                    isinstance(first.value.value, str):
                out.add(id(first.value))
    return out


def _says_process(node) -> bool:
    return bool(FIELDS.search(ast.unparse(node)))


def _strings(node, kinds: set, consts: dict | None = None) -> list:
    """The kinds among `node`'s string constants (itself, or each item of a tuple, list or set), a module constant
    of `consts` (`{name: kind}`) as its kind."""
    items = node.elts if isinstance(node, (ast.Tuple, ast.List, ast.Set)) else [node]
    consts = consts or {}
    return [x.value if isinstance(x, ast.Constant) else consts[x.id] for x in items
            if (isinstance(x, ast.Constant) and x.value in kinds) or (isinstance(x, ast.Name) and x.id in consts)]


def _constants(tree, kinds: set) -> dict:
    """`{name: kind}`: the module's constants whose value is a kind (`CNC = "cnc"`)."""
    out = {}
    for stmt in tree.body:
        if isinstance(stmt, (ast.Assign, ast.AnnAssign)) and isinstance(stmt.value, ast.Constant) and \
                stmt.value.value in kinds:
            for t in (stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]):
                if isinstance(t, ast.Name):
                    out[t.id] = stmt.value.value
    return out


def _process_ish(node, tainted: frozenset) -> bool:
    """Whether `node` says `process`, or reads a name bound from such an expression (`_taint`)."""
    return _says_process(node) or any(isinstance(n, ast.Name) and n.id in tainted for n in ast.walk(node))


FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)


def _own(scope) -> list:
    """The nodes of `scope` (a module or a function), its nested functions' bodies aside (each is its own scope)."""
    out, todo = [], list(ast.iter_child_nodes(scope))
    while todo:
        node = todo.pop()
        out.append(node)
        if not isinstance(node, FUNCTIONS):
            todo += ast.iter_child_nodes(node)
    return out


def _bindings(nodes) -> list:
    """`(target, value)` for each name binding among `nodes`: assignments, `for` loops, comprehensions, `with ... as`,
    `:=`."""
    out = []
    for n in nodes:
        if isinstance(n, ast.Assign):
            out += [(t, n.value) for t in n.targets]
        elif isinstance(n, (ast.AnnAssign, ast.NamedExpr)) and n.value is not None:
            out.append((n.target, n.value))
        elif isinstance(n, (ast.For, ast.AsyncFor, ast.comprehension)):
            out.append((n.target, n.iter))
        elif isinstance(n, ast.withitem) and n.optional_vars is not None:
            out.append((n.optional_vars, n.context_expr))
    return out


def _bound(target) -> list:
    """The names a binding's target binds (`a`, `a, (b, *c)`; not `x[k]`'s or `x.y`'s)."""
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, ast.Starred):
        return _bound(target.value)
    if isinstance(target, (ast.Tuple, ast.List)):
        return [n for t in target.elts for n in _bound(t)]
    return []


def _taint(nodes, base: frozenset) -> frozenset:
    """The names bound among `nodes` from an expression that says `process` (`process_of(...)`, `processes()[k]`, a
    process-named variable), from a `.kind`, or from another such name, with `base`'s (the enclosing scope's)."""
    names, pairs = set(base), _bindings(nodes)
    grown = True
    while grown:
        grown = False
        for target, value in pairs:
            if _process_ish(value, frozenset(names)) or (isinstance(value, ast.Attribute) and value.attr == "kind"):
                new = set(_bound(target)) - names
                if new:
                    names |= new
                    grown = True
    return frozenset(names)


def _mark_scopes(scope, base: frozenset = frozenset()) -> None:
    """Mark each comparison and `match` with the names `_taint` finds in its function or module."""
    own = _own(scope)
    tainted = _taint(own, base)
    for node in own:
        if isinstance(node, (ast.Compare, ast.Match)):
            node._tainted = tainted
        elif isinstance(node, FUNCTIONS):
            _mark_scopes(node, tainted)


def _patterns(pattern, kinds: set) -> list:
    """The kinds a `case` pattern matches by value (`case "cnc":`, `case "cnc" | "cast":`)."""
    if isinstance(pattern, ast.MatchValue):
        return _strings(pattern.value, kinds)
    if isinstance(pattern, ast.MatchOr):
        return [k for p in pattern.patterns for k in _patterns(p, kinds)]
    if isinstance(pattern, ast.MatchAs) and pattern.pattern is not None:
        return _patterns(pattern.pattern, kinds)
    return []


def _within(node, kinds: set) -> list:
    """The kinds `node` gives as its value: a string constant, or either branch of a conditional (`"fdm" if a else
    "none"`, its test aside: `"fdm" in data` reads a section, not a process), or a boolean's operands."""
    if isinstance(node, ast.Constant):
        return [node.value] if node.value in kinds else []
    if isinstance(node, ast.IfExp):
        return _within(node.body, kinds) + _within(node.orelse, kinds)
    if isinstance(node, ast.BoolOp):
        return [k for v in node.values for k in _within(v, kinds)]
    return []


def _table(value, kinds: set) -> list:
    """The kinds a table of kinds holds: a dict keyed only by kinds, or a tuple, list or set of kinds alone."""
    if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id in ("frozenset", "set", "tuple") \
            and len(value.args) == 1:
        value = value.args[0]
    if isinstance(value, ast.Dict):
        keys = value.keys
    elif isinstance(value, (ast.Tuple, ast.List, ast.Set)):
        keys = value.elts
    else:
        return []
    if keys and all(isinstance(k, ast.Constant) and k.value in kinds for k in keys):
        return [k.value for k in keys]
    return []


def literal_kinds(tree, kinds: set) -> list:
    """Each kind a module's code reads as a process, once per place (the module docstring's rules)."""
    out, consts = [], _constants(tree, kinds)
    _mark_scopes(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            operands, tainted = [node.left, *node.comparators], node._tainted
            for i, x in enumerate(operands):
                found = _strings(x, kinds, consts)
                if found and any(_process_ish(y, tainted) for j, y in enumerate(operands) if j != i):
                    out += found
        elif isinstance(node, ast.Match):
            if _process_ish(node.subject, node._tainted):
                out += [k for case in node.cases for k in _patterns(case.pattern, kinds)]
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            a = node.args
            pairs = list(zip(a.args[len(a.args) - len(a.defaults):], a.defaults)) + \
                [(arg, d) for arg, d in zip(a.kwonlyargs, a.kw_defaults) if d is not None]
            out += [k for arg, d in pairs if FIELDS.search(arg.arg) for k in _within(d, kinds)]
        elif isinstance(node, ast.Call):
            out += [k for kw in node.keywords if kw.arg and FIELDS.search(kw.arg) for k in _within(kw.value, kinds)]
            f = node.func
            if isinstance(f, ast.Attribute) and f.attr == "get" and node.args and _says_process(f.value):
                out += _strings(node.args[0], kinds)
        elif isinstance(node, ast.Dict):
            out += [k for key, v in zip(node.keys, node.values) if isinstance(key, ast.Constant)
                    and isinstance(key.value, str) and FIELDS.search(key.value) for k in _within(v, kinds)]
        elif isinstance(node, ast.Subscript):
            s = node.slice
            if isinstance(s, ast.Constant) and isinstance(s.value, str) and FIELDS.search(s.value):
                assigned = getattr(node, "_assigned", None)  # `x["process"] = value` (`_assigned_first`)
                if assigned is not None:
                    out += _within(assigned, kinds)
            elif _says_process(node.value):
                out += _strings(s, kinds)
    for scope in [tree] + [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
        for stmt in scope.body:
            value = stmt.value if isinstance(stmt, (ast.Assign, ast.AnnAssign)) else None
            if value is not None:
                out += _table(value, kinds)
    return out


def _assigned_first(tree) -> None:
    """Mark each `x["process"] = value`'s target with its value before the walk reads the targets."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Subscript):
                    t._assigned = node.value


PATH = re.compile(r"\baicad(?:\.[A-Za-z_]\w*)+")


def kit_paths(tree, packages: tuple, name: str = "", is_package: bool = False) -> list:
    """The process kits' packages (or `aicad.processes`) a module imports or names in a string, once per place: `from
    aicad.kits import machining` as `aicad.kits.machining`, a relative import resolved against the module `name`."""
    skip = _docstrings(tree)
    roots = (*packages, "aicad.processes")

    def owner(path: str) -> str | None:
        return next((r for r in roots if path == r or path.startswith(r + ".")), None)

    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            paths = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = _resolve(node, name, is_package)
            paths = [base, *(f"{base}.{a.name}" for a in node.names)]
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip:
            paths = PATH.findall(node.value)
        else:
            continue
        out += [o for o in {owner(p) for p in paths} if o is not None]
    return out


def _counts() -> tuple[dict, dict]:
    kinds, packages = _registry()
    literals, paths = {}, {}
    for name, m in modules().items():
        if not _core(name):
            continue
        tree = ast.parse(m.text)  # a fresh tree: the rules mark nodes
        _assigned_first(tree)
        for k in literal_kinds(tree, kinds):
            literals[(name, k)] = literals.get((name, k), 0) + 1
        for p in kit_paths(tree, packages, name, m.path.name == "__init__.py"):
            paths[(name, p)] = paths.get((name, p), 0) + 1
    return literals, paths


@pytest.fixture(scope="module")
def counts():
    return _counts()


def _ratchet(got: dict, allowed: dict, what: str) -> None:
    allowed = {key: n for key, (n, _) in allowed.items()}
    new = {key: n for key, n in got.items() if key not in allowed}
    assert not new, f"{what} in the core (go through a Process hook, or move the code into the kit): {new}"
    risen = {key: (got[key], n) for key, n in allowed.items() if got.get(key, 0) > n}
    assert not risen, f"more {what} than recorded (got, recorded): {risen}"
    fallen = {key: (got.get(key, 0), n) for key, n in allowed.items() if got.get(key, 0) < n}
    assert not fallen, f"fewer {what} than recorded: lower the allowance to (got, recorded): {fallen}"


def test_the_core_names_no_process_but_its_recorded_exceptions(counts):
    _ratchet(counts[0], LITERALS, "process kinds read as a process")


def test_the_core_reaches_no_process_kit_by_path_but_its_recorded_exceptions(counts):
    _ratchet(counts[1], PATHS, "paths into a process's kit")


def test_every_allowance_says_why():
    assert all(why.strip() for _, why in [*LITERALS.values(), *PATHS.values()])


# --- the rules themselves, on snippets (a rule that stops seeing is a ratchet that stops holding) ------------------

KINDS = {"cnc", "fdm", "cut", "sheet", "turn", "gear"}


def _kinds_in(src: str) -> list:
    tree = ast.parse(src)
    _assigned_first(tree)
    return sorted(literal_kinds(tree, KINDS))


@pytest.mark.parametrize("src, want", [
    ('if process_of(part, p).value == "cnc": pass', ["cnc"]),
    ('ok = process in ("turn", "gear")', ["gear", "turn"]),
    ('ok = m.process("pilot") != "fdm"', ["fdm"]),
    ('def f(process: str = "fdm"): pass', ["fdm"]),
    ('f(x, process="cnc" if a else "fdm")', ["cnc", "fdm"]),
    ('d = {"part": p, "process": "cnc"}', ["cnc"]),
    ('kw["process"] = "fdm" if ("fdm" in data) else "none"', ["fdm"]),
    ('p = processes()["sheet"]', ["sheet"]),
    ('p = PROCESSES.get("cut")', ["cut"]),
    ('READERS = {"cnc": a, "cut": b}', ["cnc", "cut"]),
    ('LAYERED = ("fdm",)', ["fdm"]),
    # a name bound from a process (in the same function or module), a module constant, a `match`
    ('def f(p, q):\n    kind = process_of(p, q).value\n    if kind == "cnc": pass', ["cnc"]),
    ('kind = process_of(p, q).value\ndef f():\n    return kind in ("cut", "sheet")', ["cut", "sheet"]),
    ('def f(k):\n    own = processes()[k]\n    if own.kind == "cnc": pass', ["cnc"]),
    ('def f(made):\n    kind = made.kind\n    return kind != "fdm"', ["fdm"]),
    ('def f(p):\n    for s in process_sections():\n        x = s if s != "fdm" else None', ["fdm"]),
    ('def f(process):\n    p = process\n    return p == "turn"', ["turn"]),
    ('CNC = "cnc"\ndef f(p, q):\n    return process_of(p, q).value == CNC', ["cnc"]),
    ('CNC = "cnc"\ndef f(process):\n    return process in (CNC, "gear")', ["cnc", "gear"]),
    ('match process_of(p, q).value:\n    case "cnc": pass\n    case "cut" | "sheet": pass\n    case _: pass',
     ["cnc", "cut", "sheet"]),
    ('def f(k):\n    own = processes()[k]\n    match own.kind:\n        case "fdm": pass', ["fdm"]),
    # not a process: a boolean's kind, a drawing's sheet, a placement's turn, a word among other words
    ('if kind == "cut": pass', []),
    ('fields = {"sheet": "1/1", "scale": s}', []),
    ('t = require(turn, "angle", "turn", source)', []),
    ('WORDS = ("gear", "gears", "gearbox")', []),
    ('def f(kind: str = "cut"): pass', []),
    # not a process: a name bound from one elsewhere, or only into a subscript; a constant compared with no process;
    # a match on something else
    ('def f(p, q):\n    kind = process_of(p, q).value\ndef g(kind):\n    return kind == "cut"', []),
    ('def f(kw, key):\n    kw[key] = process\n    return key == "sheet"', []),
    ('CUT = "cut"\nok = mode == CUT', []),
    ('match placement:\n    case "turn": pass', []),
])
def test_the_rules_see_a_kind_read_as_a_process_and_nothing_else(src, want):
    assert _kinds_in(src) == want


def test_the_path_rule_sees_imports_and_strings_into_a_process_kit():
    src = ('import aicad.kits.wood\nfrom aicad.kits.machining.cnc_rules import X\nh = "aicad.kits.sheet.kernel.f:g"\n'
           'from aicad.kits.cnc import tools\nfrom aicad.processes.cnc import Y\ndef f():\n    """aicad.kits.wood."""\n')
    got = sorted(kit_paths(ast.parse(src), ("aicad.kits.machining", "aicad.kits.sheet", "aicad.kits.wood")))
    assert got == ["aicad.kits.machining", "aicad.kits.sheet", "aicad.kits.wood", "aicad.processes"]


@pytest.mark.parametrize("src, name, is_package, want", [
    ("from aicad.kits import machining", "aicad.foo", False, ["aicad.kits.machining"]),
    ("from aicad.kits import joined_pairs, wood", "aicad.foo", False, ["aicad.kits.wood"]),
    ("from .kits.wood import x", "aicad.foo", False, ["aicad.kits.wood"]),
    ("from ..kits import machining", "aicad.kernel.foo", False, ["aicad.kits.machining"]),
    ("from .machining import cnc_rules", "aicad.kits", True, ["aicad.kits.machining"]),
    ("from . import machining", "aicad.kits.foo", False, ["aicad.kits.machining"]),
    # not a process kit: the kits' package itself, a kit that declares no process, a relative import elsewhere
    ("from aicad.kits import joined_pairs", "aicad.foo", False, []),
    ("from .kits.cable import x", "aicad.foo", False, []),
    ("from .wood import x", "aicad.kernel.foo", False, []),
])
def test_the_path_rule_reads_names_imported_from_a_package_and_relative_imports(src, name, is_package, want):
    got = kit_paths(ast.parse(src), ("aicad.kits.machining", "aicad.kits.wood"), name, is_package)
    assert sorted(got) == want
