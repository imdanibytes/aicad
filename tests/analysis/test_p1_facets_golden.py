"""P1 (analysis layer spec `docs/superpowers/specs/2026-11-15-aicad-analysis-layer-design.md` §2.6, §3, §4 row P1):
the identity oracle for rewiring the temperature readers onto the `temperature` facet (spec §3: every example's check
results, values and messages unchanged when no analysis is requested).

Recorded on master's code before P1 changes anything: every example whose checks read a temperature, built with only
those checks: `cables_ok` (its `current` rule reads the room's `ambient=`; its clip rules read the host's
`service_temp`), `holds` and `belt_ok` (the printed members' allowables read their `service_temp`, a stepper's 50°C
beside one). Each check result and diagnostic as its JSON reply gives it, sources relative to the example.

Numbers compare within 1e-5 relative (1e-7 absolute): the frame solves' last digits move with the BLAS thread count
(pytest -n sets one thread a worker: the plotter's frames move up to 1.8e-6 relative, a near-zero residual 4e-9
absolute), not with the code. Every string, each message's printed figures included, compares exactly.

Re-record (only on purpose):

    AICAD_RECORD_GOLDEN=1 uv run pytest tests/analysis/test_p1_facets_golden.py
"""
import gzip
import json
import math
import os
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GOLDEN = Path(__file__).resolve().parent / "golden" / "p1_facets.json.gz"
RECORD = os.environ.get("AICAD_RECORD_GOLDEN") == "1"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "exports", "renders", "fab")

# (key, project, target, the checks run)
TARGETS = [
    ("router", "examples/router", "parts/router.py", ["cables_ok"]),
    ("plotter", "examples/plotter", "parts/plotter.py", ["cables_ok", "holds", "belt_ok"]),
    ("plotter_axis", "examples/plotter_axis", "parts/axis.py", ["holds", "belt_ok"]),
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


def _same(a, b) -> bool:
    if isinstance(a, float) or isinstance(b, float):
        return (isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool)
                and math.isclose(a, b, rel_tol=1e-5, abs_tol=1e-7))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


@pytest.mark.parametrize("key,project,target,only", TARGETS, ids=[t[0] for t in TARGETS])
def test_temperature_readers_unchanged(key, project, target, only, tmp_path):
    from aicad import build_file

    root = Path(shutil.copytree(REPO / project, tmp_path / Path(project).name, ignore=IGNORE))
    reply = build_file(target, root=root, only=only).to_dict()
    got = {"checks": _rel(reply["checks"], root), "diagnostics": _rel(reply["diagnostics"], root)}
    assert got["checks"], f"{key}: no check ran"
    if RECORD:
        _write(key, got)
        return
    want = _golden().get(key)
    assert want is not None, f"no golden for {key}: record it (AICAD_RECORD_GOLDEN=1)"
    for part in ("checks", "diagnostics"):
        for i, (a, b) in enumerate(zip(got[part], want[part])):
            assert _same(a, b), f"{key} {part}[{i}] differs:\n got  {json.dumps(a)[:4000]}\n want {json.dumps(b)[:4000]}"
        assert len(got[part]) == len(want[part]), f"{key} {part}: {len(got[part])} entries, golden {len(want[part])}"
