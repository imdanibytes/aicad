"""A module's top-level name is bound once: a second binding far below the first silently changes what every function
above it reads (#142: a linkage's toggle limit was lost to a rounding constant of the same name)."""
import ast

from tests.architecture.source import SRC


def _bound(node) -> list:
    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
        return [] if node.decorator_list else [node.name]  # decorated: an overload, a registration
    targets = node.targets if isinstance(node, ast.Assign) else [node.target] if (
        isinstance(node, ast.AnnAssign) and node.value) else []
    return [t.id for t in targets if isinstance(t, ast.Name)]


def _rebound(tree) -> list:
    """The names bound again by a statement that doesn't read their first value (`TABLE = {**TABLE, ...}` does)."""
    seen, again = set(), []
    for node in tree.body:
        reads = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        names = _bound(node)
        again += [f"{name} (line {node.lineno})" for name in names if name in seen and name not in reads]
        seen.update(names)
    return again


def test_no_module_binds_a_name_twice():
    found = {str(p.relative_to(SRC)): _rebound(ast.parse(p.read_text(encoding="utf-8")))
             for p in sorted(SRC.rglob("*.py"))}
    assert {path: names for path, names in found.items() if names} == {}, "give the second its own name"


def test_the_rule_sees_a_second_binding_and_allows_one_that_builds_on_the_first():
    assert _rebound(ast.parse("A = 1\ndef f(): return A\nA = 2")) == ["A (line 3)"]
    assert _rebound(ast.parse("A = {}\nA = {**A, 'b': 1}")) == []
