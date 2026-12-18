"""The harness is test tooling: not shipped, collected by the normal suite, never importing aicad."""
import ast
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EVALS = REPO / "evals"


def _pyproject() -> dict:
    return tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))


def test_the_wheel_ships_only_the_package():
    assert _pyproject()["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"] == ["src/aicad"]


def test_the_sdist_excludes_the_harness():
    included = _pyproject()["tool"]["hatch"]["build"]["targets"]["sdist"]["only-include"]
    assert "src/aicad" in included and not any(p.lstrip("/").startswith("evals") for p in included)


def test_the_normal_suite_collects_the_harness_tests():
    options = _pyproject()["tool"]["pytest"]["ini_options"]
    assert options["testpaths"] == ["tests", "evals/tests"]
    assert "." in options["pythonpath"]
    assert any("crash" in marker for marker in options["markers"])  # the existing marker stays


def _imports_aicad(path: Path) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names if a.name.split(".")[0] == "aicad"]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            if node.module.split(".")[0] == "aicad":
                found.append(node.module)
    return found


def test_no_module_under_evals_imports_aicad():
    # the harness's modules and its tests; not the projects it runs (task `start/` parts, the layout pilot's object
    # projects, fixtures, sessions, scorer packets)
    files = [p for p in sorted(EVALS.rglob("*.py"))
             if p.relative_to(EVALS).parts[0] not in ("tasks", "runs", "blind") and "fixtures" not in p.parts
             and p.relative_to(EVALS).parts[:2] != ("layouts", "objects")]
    assert len(files) >= 10, "the scan found no modules"
    offenders = {str(p.relative_to(REPO)): _imports_aicad(p) for p in files if _imports_aicad(p)}
    assert offenders == {}


def test_the_scan_sees_each_form_of_import(tmp_path):
    for source, expected in [("import aicad", ["aicad"]), ("import aicad.cli as c", ["aicad.cli"]),
                             ("from aicad import x", ["aicad"]), ("from aicad.cli import main", ["aicad.cli"]),
                             ("from evals import aicad", []), ("from .aicad import Aicad", []),
                             ("import evals.aicad", [])]:
        path = tmp_path / "m.py"
        path.write_text(source + "\n")
        assert _imports_aicad(path) == expected, source
