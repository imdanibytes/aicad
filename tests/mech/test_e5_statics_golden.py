"""E5 (engine spec `docs/superpowers/specs/2026-11-14-aicad-mechanism-engine-design.md` §2.5, §3, §4 row E5): the
identity oracle for generalising `mech.drives_ok` (any coordinate, any motor) and adding the virtual-work statics
(spec §3: every existing result, value and message unchanged).

Recorded on master's code before E5 changes anything: every example and probe fixture that yields `drives_ok` or
`stands_ok`, built with only those checks (`build_file(..., only=)`), each check result and diagnostic as its JSON
reply gives it, sources relative to the example.

Re-record (only on purpose):

    AICAD_RECORD_GOLDEN=1 uv run pytest tests/mech/test_e5_statics_golden.py
"""
import gzip
import json
import os
import shutil
from pathlib import Path

import pytest

from tests.golden_compare import unlevelled

REPO = Path(__file__).resolve().parents[2]
GOLDEN = Path(__file__).resolve().parent / "golden" / "e5_statics.json.gz"
RECORD = os.environ.get("AICAD_RECORD_GOLDEN") == "1"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "exports", "renders", "fab")

# (key, project, target, the checks run)
QUICK = [
    ("plotter_axis_drives", "examples/plotter_axis", "parts/axis.py", ("drives",)),
    ("plotter_drives", "examples/plotter", "parts/plotter.py", ("drives",)),
    ("plotter_probe_drives", "tests/fixtures/plotter_probe", "parts/plotter.py", ("drives",)),
    ("plotter_probe2_drives", "tests/fixtures/plotter_probe2", "parts/nplotter.py", ("drives",)),
    ("chair_stands", "examples/chair", "parts/chair.py", ("seat 1300N", "front edge 1300N")),
]
SLOW = [
    ("router_drives", "examples/router", "parts/router.py", ("drives",)),
    ("weak_router_drives", "examples/router", "variants/weak_router.py", ("drives",)),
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


def _run(key, project, target, only, tmp_path):
    from aicad import build_file

    root = Path(shutil.copytree(REPO / project, tmp_path / Path(project).name, ignore=IGNORE))
    reply = build_file(target, root=root, only=list(only)).to_dict()
    got = {"checks": _rel(unlevelled(reply["checks"]), root), "diagnostics": _rel(reply["diagnostics"], root)}
    assert got["checks"], f"{key}: no check ran"
    if RECORD:
        _write(key, got)
        return
    want = _golden().get(key)
    assert want is not None, f"no golden for {key}: record it (AICAD_RECORD_GOLDEN=1)"
    for part in ("checks", "diagnostics"):
        for i, (a, b) in enumerate(zip(got[part], want[part])):
            assert a == b, f"{key} {part}[{i}] differs:\n got  {json.dumps(a)[:3000]}\n want {json.dumps(b)[:3000]}"
        assert len(got[part]) == len(want[part]), f"{key} {part}: {len(got[part])} entries, golden {len(want[part])}"


@pytest.mark.parametrize("key,project,target,only", QUICK, ids=[c[0] for c in QUICK])
def test_drives_and_stands_unchanged(key, project, target, only, tmp_path):
    _run(key, project, target, only, tmp_path)


@pytest.mark.slow
@pytest.mark.parametrize("key,project,target,only", SLOW, ids=[c[0] for c in SLOW])
def test_router_drives_unchanged(key, project, target, only, tmp_path):
    _run(key, project, target, only, tmp_path)
