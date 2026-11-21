"""Open core O4 (spec §4.5, §5 row O4): a material's values are the registry's (`aicad.materials`), not a table of the
core's. A ratchet over `src/aicad` outside `aicad.kits` and `aicad.materials`: no dict (at module, class or function
level) keyed by material names, at least half its keys registered materials (`aicad.materials.names()`, the live
registry: the core's and every built-in kit's), whose values are numbers (a number, or a tuple, list, call or
arithmetic holding one, or a module constant that is one: `{"pla": 1.24}`, `{"petg": (SN, 52.0)}`,
`{"steel": Factor(0.8, SRC)}`). A material's figure goes on its `Material` or a kit's `Values`, read through
`value(...)`/`model(...)`.

A table is a dict display (its `**` splats aside; a key a string or a tuple led by one: `{("pla", "fdm"): 2300}`), a
`dict(pla=1.24)` call or a tuple or list of (name, value) pairs; its value a number at any depth (a nested dict's too)
or a module constant or one of its function's own that is one.

What is left is recorded here with its count and why, exactly: one that rises fails (declare the values in the
registry), one that falls fails too, so the ratchet is lowered with it. None is a scalar property of a material
alone."""
import ast

import pytest

from tests.architecture.source import modules

# (module, the function or class it is in, None at module level): (count, why it stays)
ALLOWED = {
    ("aicad.flex_rules", None): (1, "FATIGUE: printed PETG's S-N curve (Kim and Huang, R 0.4), a curve of points the "
                                    "registry has no value kind for yet (spec §4.5: richer values after phase one)"),
    ("aicad.structure.data", "capacity"): (2, "a fastener's pull-out in a printed material, per (fastener kind, "
                                              "size, material): a joint's figure, not the material's"),
    ("aicad.electrics.device_catalogue", None): (2, "an inductive sensor's reduction factor by target material "
                                                    "(SwitchSpec factors=, two catalogue rows): the sensor's figure, "
                                                    "not the target's"),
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
    if isinstance(v, (ast.Tuple, ast.List, ast.Set)):
        return any(_numeric(e, consts, depth) for e in v.elts)
    if isinstance(v, ast.Dict):
        return any(_numeric(e, consts, depth) for e in v.values)
    if isinstance(v, ast.Call):
        return any(_numeric(a, consts, depth) for a in (*v.args, *(k.value for k in v.keywords)))
    if isinstance(v, ast.Name) and depth < 2 and v.id in consts:
        return _numeric(consts[v.id], consts, depth + 1)
    return False


def _word(key) -> str | None:
    """A key's material word: a string, or a tuple's first string (`("pla", "fdm")`), else None."""
    if isinstance(key, ast.Constant) and isinstance(key.value, str):
        return key.value
    if isinstance(key, ast.Tuple) and key.elts and isinstance(key.elts[0], ast.Constant) \
            and isinstance(key.elts[0].value, str):
        return key.elts[0].value
    return None


def _entries(node) -> list | None:
    """`[(key's word, value)]` of a table `node` is, else None: a dict display (its `**` splats left out), `dict(pla=1,
    ...)`, or a tuple or list of (name, value) pairs."""
    if isinstance(node, ast.Dict):
        return [(_word(k), v) for k, v in zip(node.keys, node.values) if k is not None]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "dict" and node.keywords:
        return [(k.arg, k.value) for k in node.keywords if k.arg is not None]
    if isinstance(node, (ast.Tuple, ast.List)) and node.elts and all(
            isinstance(e, ast.Tuple) and len(e.elts) == 2 for e in node.elts):
        return [(_word(e.elts[0]), e.elts[1]) for e in node.elts]
    return None


def _scopes(tree) -> dict:
    scope_of: dict = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            scope_of[child] = node.name if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) \
                else scope_of.get(node)
    return scope_of


def material_tables(tree, names: set) -> list:
    """`(scope, line)` of each table in `tree` (`_entries`: a dict, a `dict(...)` of keywords, a tuple of pairs)
    keyed by material names (half its keys or more; a key a string, or a tuple led by one) with a numeric value (a
    number at any depth, a nested dict's too, or a module constant or one of its function's own that is one)."""
    consts = {n.targets[0].id: n.value for n in ast.walk(tree)
              if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)}
    scope_of = _scopes(tree)
    out = []
    for node in ast.walk(tree):
        entries = _entries(node)
        if not entries or any(word is None for word, _ in entries):
            continue
        hits = sum(word in names for word, _ in entries)
        if hits and hits * 2 >= len(entries) and any(_numeric(v, consts) for _, v in entries):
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
    ('A = {("pla", "fdm"): 2300, ("petg", "fdm"): 1500}', [(None, 1)]),
    ('A = {"pla": {"fdm": 2300}}', [(None, 1)]),
    ('A = {**B, "pla": 1.24}', [(None, 1)]),
    ('A = dict(pla=1.24, petg=1.27)', [(None, 1)]),
    ('A = (("steel", 1.0), ("pla", 0.5))', [(None, 1)]),
    ('def f():\n    e = 2300\n    return {"pla": e}', [("f", 3)]),
    # not a table of the materials' figures: words, a table mostly of other keys, a number keyed by no material
    ('A = {"pla": "PET", "petg": "PET"}', []),
    ('A = {"pla": 1, "a": 2, "b": 3}', []),
    ('A = {"thing": 1.0}', []),
    ('A = (("pla", "PET"), ("petg", "PET"))', []),
    ('A = ((1, 2), (3, 4))', []),
])
def test_the_rule_sees_a_material_table_and_nothing_else(src, want):
    assert material_tables(ast.parse(src), {"pla", "petg", "steel"}) == want
