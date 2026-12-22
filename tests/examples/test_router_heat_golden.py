"""P2 and P3 on the router (analysis layer spec §4): the heat table `aicad analyse parts/router.py --facet heat` prints,
and the driver bay's temperatures `variants/thermal_router.py` solves, each against a golden.

- Heat: each leaf's W (to 1e-6 relative: the cables' drawn lengths are OCCT's) and every part the circuits give no
  figure for, its message naming it and the `thermal.source(self.<part>, ...)` line. Re-recorded in heat round two
  (P7): the drivers, motors, spindle, governor, contactor and bay fan have the electrics kit's loss figures, so
  `variants/thermal_router.py` no longer states them (the bay runs warmer: the governor's 56W against the 10W stated).
- The driver bay: the drivers, the supplies, the board, the converter and the governor, nominal and band (to 0.05K);
  the band solved in the sparse steps that keep it within the spec's 10s.

Re-record (only on purpose):

    AICAD_RECORD_GOLDEN=1 uv run pytest tests/examples/test_router_heat_golden.py
"""
import json
import math
import os
import shutil
from collections import Counter
from pathlib import Path

import pytest

from tests.helpers import counted

REPO = Path(__file__).resolve().parents[2]
GOLDEN = Path(__file__).resolve().parents[1] / "fixtures" / "golden" / "p2_p3_router.json"
RECORD = os.environ.get("AICAD_RECORD_GOLDEN") == "1"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "exports", "renders", "fab")
BAY = ("drv_x", "drv_y", "drv_z", "psu", "psu24", "board", "converter", "governor")


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    return Path(shutil.copytree(REPO / "examples/router", tmp_path_factory.mktemp("p2") / "router", ignore=IGNORE))


def _golden() -> dict:
    return json.loads(GOLDEN.read_text()) if GOLDEN.exists() else {}


def _write(key: str, value) -> None:
    data = _golden()
    data[key] = value
    GOLDEN.write_text(json.dumps(data, sort_keys=True, indent=1, ensure_ascii=False) + "\n")


def _analyse(project, target):
    from aicad.analyse import analyse
    from aicad.cache import BuildCache

    return analyse(target, project, cache=BuildCache.for_root(project))


def _rel(path: str) -> str:
    return path.split(".", 1)[-1]


def test_router_heat_table(project):
    from aicad.analyse import text_lines

    out = _analyse(project, "parts/router.py")
    assert not out.errors, out.errors
    heat = out.facets["heat"]
    got = {"heat": {_rel(k.path): round(v, 9) for k, v in heat.values.items() if v != 0},
           "zero": len([v for v in heat.values.values() if v == 0]),
           "missing": {_rel(k.path): m for k, m in heat.missing.items()}}
    text = "\n".join(text_lines(out, ["heat"]))
    assert "heat[part] W:" in text and "psu " in text
    # missing-input names the part and the spelling that supplies it
    assert "state its heat in Router.checks(): yield thermal.source(self.board, <W>)" in got["missing"]["board"]
    with pytest.raises(Exception) as err:
        heat.of(next(k for k in heat.missing if k.path.endswith(".board")))
    assert getattr(err.value, "code", None) == "missing-input"
    # heat round two: the drivers, motors, spindle, governor, contactor and fan have loss figures (16 unknown -> 4)
    assert set(got["missing"]) == {"board", "board_feed", "converter", "psu24"}, sorted(got["missing"])
    assert math.isclose(got["heat"]["x.motor"], 2 * 2.8 ** 2 * 0.9, rel_tol=1e-9)
    assert math.isclose(got["heat"]["drv_x"], 1.0 + 2 * 0.1 * 2.8 ** 2 + 2 * 0.004 * 48 * 2.8, rel_tol=1e-9)
    assert math.isclose(got["heat"]["fan"], 2.4, rel_tol=1e-9)
    if RECORD:
        _write("router_heat", got)
        return
    want = _golden()["router_heat"]
    assert got["missing"] == want["missing"]
    assert got["zero"] == want["zero"]
    assert got["heat"].keys() == want["heat"].keys()
    for k, v in want["heat"].items():
        assert math.isclose(got["heat"][k], v, rel_tol=1e-6, abs_tol=1e-9), (k, got["heat"][k], v)


def test_driver_bay_temperatures(project, monkeypatch):
    from scipy.sparse import linalg

    from aicad.kits.thermal import thermal_network

    steps, fill = Counter(), []
    counted(monkeypatch, steps, linalg, "splu")
    counted(monkeypatch, steps, thermal_network, "_system")
    factor = linalg.splu
    monkeypatch.setattr(linalg, "splu", lambda g, **how: fill.append((lu := factor(g, **how)).L.nnz) or lu)

    out = _analyse(project, "variants/thermal_router.py")
    assert not out.errors, out.errors
    # what keeps it within 10s (4.8s of CPU here; 10.5s on a slower CI machine doing the same steps, so counted, not
    # timed): the network assembled once a band end and once nominal, each point one sparse factorisation (1,780) that
    # fills little (531 of the 21,736 a dense one of its 208 nodes would)
    assert steps["_system"] <= 5 and steps["splu"] <= 2000 and max(fill) <= 1000, (steps, max(fill))
    assert [r.status for r in out.results] == ["pass"] * 4, [(r.name, r.message) for r in out.results]
    [(scope, temps)] = out.of("temperature")
    got = {}
    for k, t in temps.values.items():
        if k.kind == "part" and _rel(k.path) in BAY:
            lo, hi = temps.bands[k]
            got[_rel(k.path)] = [round(t, 3), round(lo, 3), round(hi, 3)]
    assert set(got) == set(BAY)
    if RECORD:
        _write("driver_bay", got)
        return
    want = _golden()["driver_bay"]
    for k, (t, lo, hi) in want.items():
        assert got[k] == pytest.approx([t, lo, hi], abs=0.05), (k, got[k], want[k])
