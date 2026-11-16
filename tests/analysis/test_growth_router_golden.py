"""The growth kit on the router (`examples/router/variants/growth_router.py`): the thermal variant's temperatures and
the machine's free growth from its base, against a golden.

- The cutter's tip, the spindle's clamp and the motors' shaft tips: each shift and its band (to 1µm).
- How many ports are shifted and how many are not (each with why), and growth.free's line passes.

Re-record (only on purpose):

    AICAD_RECORD_GOLDEN=1 uv run pytest tests/analysis/test_growth_router_golden.py
"""
import json
import os
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GOLDEN = Path(__file__).resolve().parent / "golden" / "growth_router.json"
RECORD = os.environ.get("AICAD_RECORD_GOLDEN") == "1"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "exports", "renders", "fab")
PORTS = ("x.z.cutter.tip", "x.z.spindle.clamp", "x.motor.shaft_tip", "y.motor.shaft_tip", "x.z.motor.shaft_tip")


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    return Path(shutil.copytree(REPO / "examples/router", tmp_path_factory.mktemp("growth") / "router",
                                ignore=IGNORE))


def _rel(path: str) -> str:
    return path.split(".", 1)[-1]


def test_router_free_growth(project):
    from aicad.analyse import analyse
    from aicad.cache import BuildCache

    out = analyse("variants/growth_router.py", project, cache=BuildCache.for_root(project))
    assert not out.errors, out.errors
    line = next(r for r in out.results if r.name == "growth.free")
    assert line.status == "pass" and "free expansion only" in line.message, line.message
    [(_, shift)] = out.of("shift")
    got = {"known": len(shift.values), "not_known": len(shift.missing), "ports": {}}
    for k, v in shift.values.items():
        if _rel(k.path) in PORTS:
            lo, hi = shift.bands[k]
            got["ports"][_rel(k.path)] = [[round(x, 6) for x in v], [round(x, 6) for x in lo],
                                          [round(x, 6) for x in hi]]
    assert set(got["ports"]) == set(PORTS)
    for k, (v, lo, hi) in got["ports"].items():
        assert all(a <= b <= c for a, b, c in zip(lo, v, hi)), k
    if RECORD:
        GOLDEN.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
        return
    want = json.loads(GOLDEN.read_text())
    assert (got["known"], got["not_known"]) == (want["known"], want["not_known"])
    for k, rows in want["ports"].items():
        for g, w in zip(got["ports"][k], rows):
            assert g == pytest.approx(w, abs=1e-3), (k, got["ports"][k], rows)
