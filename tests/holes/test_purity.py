"""aicad.hole is pure Python (M6a Task 3): no module of it imports OCP or aicad.kernel, as tests/test_meta.py holds
for the other pure layers."""
import ast

import pytest

from tests.test_meta import _imports, _modules

HOLE = [(name, path) for name, path in _modules() if (name == "aicad.hole" or name.startswith("aicad.hole."))
        and ".kernel" not in name]  # its kernel side, `aicad.hole.kernel`, is not pure


def test_aicad_hole_has_modules():
    assert {name for name, _ in HOLE} >= {"aicad.hole", "aicad.hole.spec", "aicad.hole.make"}


@pytest.mark.parametrize("module, path", HOLE, ids=[name for name, _ in HOLE])
def test_aicad_hole_never_imports_ocp_or_the_kernel(module, path):
    imported = _imports(ast.parse(path.read_text()), module)
    assert not {m for m in imported if m == "OCP" or m.startswith(("OCP.", "aicad.kernel"))}, module
