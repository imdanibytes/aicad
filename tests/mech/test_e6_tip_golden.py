"""E6 (engine spec `docs/superpowers/specs/2026-11-14-aicad-mechanism-engine-design.md` §2.6, §3, §4 row E6): the
identity oracle for moving `mech.tip_ok` onto the generic `structure.stiffness_ok` (spec §3: every existing result,
value and message unchanged; E6 is done when the router's tip results are identical).

Recorded on master's code before E6 changes anything: every example that yields `tip_ok` (the router, its weak
variant, HTMCNC) and building-mechanisms' router-tip recipe (`tests/skills/recipes.py` `ROUTER_TIP`), built with
only those checks (`build_file(..., only=["tip_ok"])`), each check result and diagnostic as its JSON reply gives it,
sources relative to the example.

Re-record (only on purpose):

    AICAD_RECORD_GOLDEN=1 uv run pytest tests/mech/test_e6_tip_golden.py
"""
import gzip
import json
import os
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GOLDEN = Path(__file__).resolve().parent / "golden" / "e6_tip.json.gz"
RECORD = os.environ.get("AICAD_RECORD_GOLDEN") == "1"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "exports", "renders", "fab")

# (key, project, target, a project file written into the copy first or None)
TARGETS = [
    ("htmcnc", "examples/htmcnc", "parts/htmcnc.py", None),
    ("router", "examples/router", "parts/router.py", None),
    ("weak_router", "examples/router", "variants/weak_router.py", None),
    ("router_tip_recipe", "examples/router", "parts/router_tip.py", "ROUTER_TIP"),
]


def _golden() -> dict:
    if not GOLDEN.exists():
        return {}
    with gzip.open(GOLDEN, "rt", encoding="utf-8") as f:
        return json.load(f)


def _write(key: str, value) -> None:
    data = _golden()
    data[key] = value
    GOLDEN.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(GOLDEN, "wt", encoding="utf-8") as f:
        json.dump(data, f, sort_keys=True, indent=0)


def _rel(obj, root: Path):
    if isinstance(obj, str):
        return obj.replace(str(root) + os.sep, "").replace(str(REPO) + os.sep, "")
    if isinstance(obj, list):
        return [_rel(x, root) for x in obj]
    if isinstance(obj, dict):
        return {k: _rel(v, root) for k, v in obj.items()}
    return obj


def _run(key, project, target, written, tmp_path):
    from aicad import build_file

    root = Path(shutil.copytree(REPO / project, tmp_path / Path(project).name, ignore=IGNORE))
    if written is not None:
        from tests.skills import recipes

        (root / target).write_text(getattr(recipes, written))
    reply = build_file(target, root=root, only=["tip_ok"]).to_dict()
    got = {"checks": _rel(reply["checks"], root), "diagnostics": _rel(reply["diagnostics"], root)}
    assert got["checks"], f"{key}: no check ran"
    if RECORD:
        _write(key, got)
        return
    want = _golden().get(key)
    assert want is not None, f"no golden for {key}: record it (AICAD_RECORD_GOLDEN=1)"
    for part in ("checks", "diagnostics"):
        for i, (a, b) in enumerate(zip(got[part], want[part])):
            assert a == b, f"{key} {part}[{i}] differs:\n got  {json.dumps(a)[:4000]}\n want {json.dumps(b)[:4000]}"
        assert len(got[part]) == len(want[part]), f"{key} {part}: {len(got[part])} entries, golden {len(want[part])}"


@pytest.mark.slow
@pytest.mark.parametrize("key,project,target,written", TARGETS, ids=[c[0] for c in TARGETS])
def test_tip_ok_unchanged(key, project, target, written, tmp_path):
    _run(key, project, target, written, tmp_path)
