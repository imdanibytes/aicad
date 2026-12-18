"""E2 (engine spec `docs/superpowers/specs/2026-11-14-aicad-mechanism-engine-design.md` §4): the identity oracle for
moving `cables_ok(by=)`, `reach(at=)` and `render --animate` onto the mechanism's poses (spec §3: every result,
value and message unchanged).

Recorded on the code before E2 changes anything:

- **checks**: each example that declares a `cables_ok` or a `reach(at=)` built with only those checks (`build_file(...,
  only=)`), every check result and diagnostic kept as its JSON reply gives it (a source as a path relative to the
  example, so a checkout's place never moves it);
- **frames**: `kernel.animate._frame_moves`' moves of each example's motion ports at fractions 0, 0.37 and 1 of their
  ranges, each moved unit's world transform rounded to 1e-9.

Re-record (only on purpose):

    AICAD_RECORD_GOLDEN=1 uv run pytest tests/mech/test_e2_poses_golden.py
"""
import gzip
import json
import math
import os
import shutil
from pathlib import Path

import pytest

from tests.golden_compare import unlevelled

REPO = Path(__file__).resolve().parents[2]
GOLDEN = Path(__file__).resolve().parent / "golden" / "e2_poses.json.gz"
RECORD = os.environ.get("AICAD_RECORD_GOLDEN") == "1"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "exports", "renders", "fab")

# (key, example, target, the check prefixes it runs)
CHECKS = [
    ("plotter", "examples/plotter", "parts/plotter.py", ("cables_ok", "reach")),
    ("plotter_axis", "examples/plotter_axis", "parts/axis.py", ("reach",)),
    ("router", "examples/router", "parts/router.py", ("cables_ok", "reach")),
]
# (key, example, target, motion ports moved together)
FRAMES = [
    ("chair", "examples/chair", "parts/chair.py", ("folding",)),
    ("plotter", "examples/plotter", "parts/plotter.py", ("x.travel", "y.travel")),
]
TS = (0.0, 0.37, 1.0)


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
    """`obj` with every string holding `root` or the repo made relative (a checkout's place is no part of it)."""
    if isinstance(obj, str):
        return obj.replace(str(root) + os.sep, "").replace(str(REPO) + os.sep, "")
    if isinstance(obj, list):
        return [_rel(x, root) for x in obj]
    if isinstance(obj, dict):
        return {k: _rel(v, root) for k, v in obj.items()}
    return obj


def _copy(example: str, tmp_path: Path) -> Path:
    return Path(shutil.copytree(REPO / example, tmp_path / Path(example).name, ignore=IGNORE))


def _compare(key: str, got) -> None:
    if RECORD:
        _write(key, got)
        return
    want = _golden().get(key)
    assert want is not None, f"no golden for {key}: record it (AICAD_RECORD_GOLDEN=1)"
    if got == want:
        return
    if isinstance(got, list) and isinstance(want, list):
        for i, (g, w) in enumerate(zip(got, want)):
            assert g == w, f"{key}[{i}] differs:\n got  {json.dumps(g)[:3000]}\n want {json.dumps(w)[:3000]}"
        assert len(got) == len(want), f"{key}: {len(got)} entries, golden {len(want)}"
    assert got == want, f"{key} differs"


@pytest.mark.slow
@pytest.mark.parametrize("key,example,target,only", CHECKS, ids=[c[0] for c in CHECKS])
def test_check_results_unchanged(key, example, target, only, tmp_path):
    from aicad import build_file

    root = _copy(example, tmp_path)
    result = build_file(target, root=root, only=list(only), level="heavy")  # each reach read in full, as recorded
    reply = result.to_dict()
    graduated = [row for row in reply["checks"] if row["name"].startswith("reach")]  # Reach: fast and heavy forms
    assert graduated or "reach" not in only, f"{key}: no reach ran"
    for row in graduated:  # the form recorded: reach's whole approach
        assert row.get("level") == "heavy", (row["name"], row.get("level"))
    got = {"checks": _rel(unlevelled(reply["checks"]), root),
           "diagnostics": _rel(reply["diagnostics"], root)}
    assert got["checks"], f"{key}: no check ran"
    if RECORD:
        _write(f"checks:{key}", got)
        return
    want = _golden().get(f"checks:{key}")
    assert want is not None, f"no golden for {key}: record it (AICAD_RECORD_GOLDEN=1)"
    for part in ("checks", "diagnostics"):
        g, w = got[part], want[part]
        for i, (a, b) in enumerate(zip(g, w)):
            assert a == b, f"{key} {part}[{i}] differs:\n got  {json.dumps(a)[:3000]}\n want {json.dumps(b)[:3000]}"
        assert len(g) == len(w), f"{key} {part}: {len(g)} entries, golden {len(w)}"


def _num(x: float):
    r = round(float(x), 9)
    return 0.0 if r == 0 or math.isnan(r) else r


def _trsf(t) -> list:
    return [[_num(t.Value(i, j)) for j in range(1, 5)] for i in range(1, 4)]


@pytest.mark.slow
@pytest.mark.parametrize("key,example,target,ports", FRAMES, ids=[f[0] for f in FRAMES])
def test_animate_frames_unchanged(key, example, target, ports, tmp_path):
    from aicad import build_file
    from aicad.checks import RigidSweep
    from aicad.kernel.animate import _frame_moves
    from aicad.mechanism import motion_named

    root = _copy(example, tmp_path)
    result = build_file(target, root=root, checks=False)
    built = result.built
    assert built is not None, [d.message for d in result.diagnostics if d.level == "error"]
    found = [motion_named(built.part, p, what="animate", code="bad-render-args") for p in ports]
    stub = RigidSweep(name="animate")
    got = []
    for t in TS:
        _, moves = _frame_moves(built, found, t, stub)
        got.append([[str(k), _trsf(v)] for k, v in sorted(moves.items(), key=lambda kv: str(kv[0]))])
    _compare(f"frames:{key}", got)
