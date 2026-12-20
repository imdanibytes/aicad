"""P8 on the router (analysis layer spec §4): the router's first mode through the facet, `first_mode[structure]` from
`variants/modes_router.py`'s `vibration.modes(of=tip)`, is identical to the "first mode" lines its `tip_ok wood`
prints at the fallback modulus (the lowest of them, with the least Dunkerley and Rayleigh bounds), and against a
golden (to 1e-6 relative: the loop's masses are OCCT's mass properties).

Re-record (only on purpose):

    AICAD_RECORD_GOLDEN=1 uv run pytest tests/examples/test_router_vibration_golden.py
"""
import json
import os
import re
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GOLDEN = Path(__file__).resolve().parents[1] / "fixtures" / "golden" / "p8_router_modes.json"
RECORD = os.environ.get("AICAD_RECORD_GOLDEN") == "1"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "exports", "renders", "fab")
LINE = re.compile(r"first mode ([0-9.e+]+)Hz \(lumped; Dunkerley ([0-9.e+]+) ≤ f ≤ Rayleigh ([0-9.e+]+)\)")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    from aicad.project import build_file

    project = Path(shutil.copytree(REPO / "examples/router", tmp_path_factory.mktemp("p8") / "router", ignore=IGNORE))
    return build_file("variants/modes_router.py", root=project, only=["tip_ok", "vibration"])


def test_router_f1_is_tip_oks_first_mode(built):
    checks = {c.name: c for c in built.checks}
    tip = next(c for name, c in checks.items() if name.startswith("tip_ok"))
    lines = [tuple(float(v) for v in m) for m in LINE.findall(tip.message)]
    assert len(lines) == 3, tip.message
    modes = checks["vibration.modes"]
    assert modes.status == "pass", modes.message
    lumped, low, high = min(l[0] for l in lines), min(l[1] for l in lines), min(l[2] for l in lines)
    assert modes.message.startswith(f"f1 {lumped:.3g}Hz (Dunkerley {low:.3g} ≤ f ≤ Rayleigh {high:.3g}): "
                                    f"vibration.modes: tip_ok wood's loop, along ")
    assert f"{modes.measured:.3g}" == f"{lumped:.3g}"
    assert checks["vibration.mode_ok"].status == "pass"
    got = {"first_mode": modes.measured, "lines": [list(l) for l in lines], "message": modes.message}
    if RECORD:
        GOLDEN.write_text(json.dumps(got, sort_keys=True, indent=1, ensure_ascii=False) + "\n")
    want = json.loads(GOLDEN.read_text())
    assert modes.measured == pytest.approx(want["first_mode"], rel=1e-6)
    assert [list(l) for l in lines] == want["lines"] and modes.message == want["message"]
