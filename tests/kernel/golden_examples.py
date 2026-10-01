"""The 1d examples as golden `describe()` baselines (M2a Task 4).

`capture(name)` builds one example and returns `{"features": {path: type},
"describe": [...]}`. The goldens in `tests/fixtures/golden/<name>_1d.json`
were captured with it from the 1d code, before `Box` and `Cylinder` became
`Extrude` shorthands; `python -m tests.kernel.golden_examples` rewrites them
(only ever to re-baseline on purpose)."""
import json
import runpy
import shutil
import sys
import tempfile
from pathlib import Path

from aicad.kernel.evaluate import evaluate
from aicad.kernel.fingerprint import describe
from aicad.tree import part_state

REPO_ROOT = Path(__file__).parents[2]
EXAMPLES = REPO_ROOT / "tests" / "fixtures" / "projects" / "examples_1d"
GOLDEN = REPO_ROOT / "tests" / "fixtures" / "golden"
NAMES = ("enclosure", "wall_bracket", "bookshelf")


def _built(name: str, tmp: Path):
    if name == "wall_bracket":
        module = runpy.run_path(str(EXAMPLES / "wall_bracket.py"), run_name="__not_main__")
        return evaluate(module["WallBracket"]())
    from aicad.project import build_file

    root = Path(shutil.copytree(EXAMPLES / name, tmp / name,
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))
    result = build_file(f"parts/{name}.py", root=root)
    assert result.ok, result
    return result.built


def _features(built) -> dict[str, str]:
    out = {}
    features, _, _, _ = part_state(built.part)
    for feature in features:
        out[feature.path] = type(feature).__name__
    for child in built.children.values():
        out.update(_features(child))
    return out


def capture(name: str) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        built = _built(name, Path(tmp))
        return {"features": _features(built), "describe": describe(built)}


def golden_path(name: str) -> Path:
    return GOLDEN / f"{name}_1d.json"


if __name__ == "__main__":
    for name in sys.argv[1:] or NAMES:
        golden_path(name).write_text(json.dumps(capture(name), indent=1, sort_keys=True) + "\n")
        print("wrote", golden_path(name))
