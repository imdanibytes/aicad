"""Traits out of the core (open core spec §4.6): the core reads a kit's part trait by a capability it declares, never by
its name, so a kit's trait (or a project kit's) with that capability is read as the catalogue's part of the role is.

- the core (`src/aicad` outside the kits) asks `has(part, ...)` only for the core's traits (`aicad.traits.CORE`), and
  its classes declare (`traits = frozenset({...})`) only the core's;
- a kit asks for, and its classes declare, only the core's traits, its own and those of the kits it requires;
- every `capable(part, ...)` names a capability of `aicad.traits.CAPABILITIES`.

Reads the source (`tests.architecture.source`); the registry gives each kit's traits and requirements."""
import ast

from tests.architecture import source


def _kits() -> dict:
    from aicad.kit import kits

    return {k.name: k for k in kits() if k.name != "declared"}


def _kit_of(module: str, kits: dict) -> str | None:
    for name, kit in kits.items():
        if module == kit.module or module.startswith(kit.module + "."):
            return name
    return None


def _needs(name: str, kits: dict) -> set:
    """`name` and every kit it requires, through their requirements."""
    out, todo = set(), [name]
    while todo:
        k = todo.pop()
        if k in out or k not in kits:
            continue
        out.add(k)
        todo += list(kits[k].requires)
    return out


def _literals(call: ast.Call) -> list:
    return [a.value for a in call.args[1:] if isinstance(a, ast.Constant) and isinstance(a.value, str)]


def _reads(tree) -> tuple:
    """(the trait names `has` is asked for, the capabilities `capable` is, the trait names classes declare)."""
    asked, capable, declared = [], [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
            if fn == "has":
                asked += _literals(node)
            elif fn == "capable":
                capable += _literals(node)
        elif isinstance(node, ast.ClassDef):
            for stmt in node.body:
                if (isinstance(stmt, ast.Assign) and any(getattr(t, "id", None) == "traits" for t in stmt.targets)
                        and isinstance(stmt.value, ast.Call)):
                    for arg in stmt.value.args:
                        for el in getattr(arg, "elts", ()):
                            if isinstance(el, ast.Constant) and isinstance(el.value, str):
                                declared.append(el.value)
    return asked, capable, declared


# the catalogue's classes still in `aicad.parts` that declare the mech and cnc kits' traits: the catalog split (O5 T2)
# moves them into their kits
PENDING = {"aicad.parts.ballscrews", "aicad.parts.frame", "aicad.parts.linear", "aicad.parts.motors",
           "aicad.parts.screws"}


def test_the_core_reads_a_kits_trait_by_its_capabilities():
    from aicad.traits import CAPABILITIES, CORE

    kits = _kits()
    own = {name: {t.name for t in kit.traits} for name, kit in kits.items()}
    bad = []
    for name, m in source.modules().items():
        if ".skills." in name:  # a skill's example project is a user's code
            continue
        asked, capable, declared = _reads(m.tree)
        kit = _kit_of(name, kits)
        allowed = set(CORE) | (set().union(*(own[k] for k in _needs(kit, kits))) if kit else set())
        bad += [f"{name}: has(..., {n!r})" for n in asked if n not in allowed]
        bad += [f"{name}: traits {n!r}" for n in declared if n not in allowed and name not in PENDING]
        bad += [f"{name}: capable(..., {c!r}) (no such capability)" for c in capable if c not in CAPABILITIES]
    assert not bad, ("a trait read or declared where its kit is not required (read a kit's role by a capability "
                     f"its trait declares: aicad.traits.capable): {bad}")
