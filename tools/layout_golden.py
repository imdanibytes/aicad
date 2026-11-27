"""A layout-blind golden of a project, to prove two layouts of one object are the same object (evals/layouts).

    uv run python tools/layout_golden.py record PROJECT MAIN OUT.json
    uv run python tools/layout_golden.py compare A.json B.json

It is the open core's golden (`tests/test_open_core_golden.py`: checks, diagnostics, the tree's process and material,
each part's mass, world box and STEP colour) with what a layout may change left out: every `source` (file:line) and
the tree's class names. Paths in the tree, check names and results, diagnostics' codes and messages, and the numbers
must all agree.
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from tests.test_open_core_golden import IGNORE, _parts, _rel, _tree_rows  # noqa: E402


def _blind(obj):
    if isinstance(obj, dict):
        return {k: _blind(v) for k, v in obj.items() if k != "source"}
    if isinstance(obj, list):
        return [_blind(x) for x in obj]
    return obj


def record(project: Path, main: str) -> dict:
    from threadpoolctl import threadpool_limits

    from aicad import build_file

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(shutil.copytree(project, Path(tmp) / "p", ignore=IGNORE))
        with threadpool_limits(1):
            result = build_file(main, root=root)
        reply = result.to_dict()
        got = {"ok": reply["ok"], "checks": _blind(_rel(reply["checks"], root)),
               "diagnostics": _blind(_rel(reply["diagnostics"], root))}
        if result.built is not None:
            tree = _rel(_tree_rows(reply["tree"]), root)
            got["tree"] = {p: {k: v for k, v in row.items() if k != "class"} for p, row in tree.items()}
            got["parts"] = _parts(result)
    return got


def compare(a: dict, b: dict) -> list[str]:
    out = []
    for key in ("ok", "checks", "diagnostics"):
        if a.get(key) != b.get(key):
            out.append(f"{key} differ")
    for key in ("tree", "parts"):
        x, y = a.get(key, {}), b.get(key, {})
        if x.keys() != y.keys():
            out.append(f"{key} paths differ: only in first {sorted(x.keys() - y.keys())[:10]}, "
                       f"only in second {sorted(y.keys() - x.keys())[:10]}")
        out += [f"{key}[{p}]: {x[p]} vs {y[p]}" for p in sorted(x.keys() & y.keys()) if x[p] != y[p]][:20]
    return out


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    if cmd == "record":
        Path(args[2]).write_text(json.dumps(record(Path(args[0]).resolve(), args[1]), indent=1, sort_keys=True))
    else:
        diffs = compare(*(json.loads(Path(p).read_text()) for p in args))
        print("\n".join(diffs) or "identical")
        sys.exit(1 if diffs else 0)
