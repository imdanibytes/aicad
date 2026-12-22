"""Every boolean is made in `kernel/nondestructive.py`: there it leaves its arguments as they were (OCCT-082, #156)
and is checked finished (#204). An OpenCascade boolean made anywhere else skips both."""
import ast

from tests.architecture.source import SRC

BUILDERS = {f"BRepAlgoAPI_{name}" for name in ("Common", "Cut", "Fuse", "Section", "Splitter", "Defeaturing",
                                               "BooleanOperation")} | {"BOPAlgo_PaveFiller", "BOPAlgo_BOP"}


def _made(tree) -> set:
    return {n.name if isinstance(n, ast.alias) else n.attr if isinstance(n, ast.Attribute) else n.id
            for n in ast.walk(tree) if isinstance(n, (ast.alias, ast.Attribute, ast.Name))} & BUILDERS


def test_only_the_shared_primitives_make_a_boolean():
    found = {str(p.relative_to(SRC)): sorted(_made(ast.parse(p.read_text(encoding="utf-8"))))
             for p in sorted(SRC.rglob("*.py")) if p.name != "nondestructive.py"}
    assert {path: names for path, names in found.items() if names} == {}, "use kernel/nondestructive.py's nd_*"


def test_the_rule_sees_every_way_of_naming_one():
    for text in ("from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut", "OCP.BRepAlgoAPI.BRepAlgoAPI_Cut(a, b)"):
        assert _made(ast.parse(text)) == {"BRepAlgoAPI_Cut"}
