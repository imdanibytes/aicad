"""Open core O4 (spec §4.5, §5 row O4): a material's values are the registry's (`aicad.materials`), not a table of the
core's. A ratchet over `src/aicad` outside `aicad.kits` and `aicad.materials`: no dict (at module, class or function
level) keyed by material names, at least half its keys registered materials (`aicad.materials.names()`, the live
registry: the core's and every built-in kit's), whose values are numbers (a number, or a tuple, list, call or
arithmetic holding one, or a module constant that is one: `{"pla": 1.24}`, `{"petg": (SN, 52.0)}`,
`{"steel": Factor(0.8, SRC)}`). A material's figure goes on its `Material` or a kit's `Values`, read through
`value(...)`/`model(...)`.

What is left is recorded here with its count and why, exactly: one that rises fails (declare the values in the
registry), one that falls fails too, so the ratchet is lowered with it. Both are data T3 left on purpose: neither is a
scalar property of a material alone."""
import ast

import pytest

from tests.architecture.source import modules

# (module, the function or class it is in, None at module level): (count, why it stays)
ALLOWED = {
    ("aicad.flex_rules", None): (1, "FATIGUE: printed PETG's S-N curve (Kim and Huang, R 0.4), a curve of points the "
                                    "registry has no value kind for yet (spec §4.5: richer values after phase one)"),
    ("aicad.structure.data", "capacity"): (2, "a fastener's pull-out in a printed material, per (fastener kind, "
                                              "size, material): a joint's figure, not the material's"),
}


def _core(name: str) -> bool:
    return not any(name == p or name.startswith(p + ".") for p in ("aicad.kits", "aicad.materials"))


def _numeric(v, consts: dict, depth: int = 0) -> bool:
    if isinstance(v, ast.Constant):
        return isinstance(v.value, (int, float)) and not isinstance(v.value, bool)
    if isinstance(v, ast.UnaryOp):
        return _numeric(v.operand, consts, depth)
    if isinstance(v, ast.BinOp):
        return _numeric(v.left, consts, depth) or _numeric(v.right, consts, depth)
    if isinstance(v, (ast.Tuple, ast.List)):
        return any(_numeric(e, consts, depth) for e in v.elts)
    if isinstance(v, ast.Call):
        return any(_numeric(a, consts, depth) for a in (*v.args, *(k.value for k in v.keywords)))
    if isinstance(v, ast.Name) and depth < 2 and v.id in consts:
        return _numeric(consts[v.id], consts, depth + 1)
    return False


def material_tables(tree, names: set) -> list:
    """`(scope, line)` of each dict in `tree` keyed by material names (half its keys or more) with a numeric value."""
    consts = {n.targets[0].id: n.value for n in tree.body
              if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)}
    scope_of: dict = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            scope_of[child] = node.name if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) \
                else scope_of.get(node)
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Dict) or not node.keys:
            continue
        keys = [k.value for k in node.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
        if len(keys) != len(node.keys):
            continue
        hits = sum(k in names for k in keys)
        if hits and hits * 2 >= len(keys) and any(_numeric(v, consts) for v in node.values):
            out.append((scope_of.get(node), node.lineno))
    return out


@pytest.fixture(scope="module")
def counts() -> dict:
    from aicad import materials

    names = set(materials.names())
    out: dict = {}
    for module in modules().values():
        if _core(module.name):
            for scope, _ in material_tables(module.tree, names):
                out[(module.name, scope)] = out.get((module.name, scope), 0) + 1
    return out


def test_the_core_holds_no_material_table_but_its_recorded_exceptions(counts):
    want = {key: n for key, (n, _) in ALLOWED.items()}
    assert counts == want, {k: (counts.get(k), want.get(k)) for k in {*counts, *want} if counts.get(k) != want.get(k)}


def test_every_allowance_says_why():
    assert all(why.strip() for _, why in ALLOWED.values())


@pytest.mark.parametrize(("src", "want"), [
    ('A = {"pla": 1.24, "petg": 1.27}', [(None, 1)]),
    ('SN = ((50, 3.7),)\nF = {"petg": (SN, "a source")}', [(None, 2)]),
    ('def f():\n    return {"steel": Factor(0.8, SRC)}[m]', [("f", 2)]),
    ('class C:\n    T = {"pla": -1e-3, "box": 2}', [("C", 2)]),
    # not a table of the materials' figures: words, a table mostly of other keys, a number keyed by no material
    ('A = {"pla": "PET", "petg": "PET"}', []),
    ('A = {"pla": 1, "a": 2, "b": 3}', []),
    ('A = {"thing": 1.0}', []),
])
def test_the_rule_sees_a_material_table_and_nothing_else(src, want):
    assert material_tables(ast.parse(src), {"pla", "petg", "steel"}) == want
