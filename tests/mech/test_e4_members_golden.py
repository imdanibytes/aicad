"""E4 (engine spec `docs/superpowers/specs/2026-11-14-aicad-mechanism-engine-design.md` §2.4, §3, §4 row E4): the
identity oracle for moving drag chains and `mech.CompressionSpring` onto the member protocol (spec §3: every result,
value and message unchanged).

Recorded on the code before E4 changes anything:

- **rigs**: the drag-chain rigs of `test_r1_chains` and `test_w1_chain_mounts` (a run, its rolls over a grid and an
  exported slide, a train-driven slide, its tray, its mounts), each built and every check result and diagnostic kept
  as its JSON reply gives it;
- **router**: the router's `turns` checks (its drag chains in the sweep), built with only those (`build_file(...,
  only=)`), a source as a path relative to the example;
- **springs**: the valve's and the diaphragm valve's `mech.CompressionSpring` values and their checks, read without
  building (pure Python).

Re-record (only on purpose):

    AICAD_RECORD_GOLDEN=1 uv run pytest tests/mech/test_e4_members_golden.py
"""
import gzip
import json
import math
import os
import shutil
from pathlib import Path

import pytest

from tests.golden_compare import assert_entries, mismatch, unlevelled
from tests.helpers import swept_in_full

REPO = Path(__file__).resolve().parents[2]
GOLDEN = Path(__file__).resolve().parent / "golden" / "e4_members.json.gz"
RECORD = os.environ.get("AICAD_RECORD_GOLDEN") == "1"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "exports", "renders", "fab")

# (key, module, rig class, its params, extra class attributes): the chain rigs, each built with its checks
RIGS = [
    ("run_clear", "tests.mech.test_r1_chains", "Run", {}, {}),
    ("run_bend", "tests.mech.test_r1_chains", "Run", {"post_x": 210}, {}),
    ("run_short", "tests.mech.test_r1_chains", "Run", {"stroke": 200}, {}),
    ("grid_post", "tests.mech.test_r1_chains", "Grid", {"post_x": 210}, {}),
    ("grid_block_three", "tests.mech.test_r1_chains", "Grid", {"block_x": 210}, {"three": True}),
    ("grid_clear", "tests.mech.test_r1_chains", "Grid", {"post_x": 260, "block_x": 240}, {}),
    ("carried", "tests.mech.test_r1_chains", "Carried", {}, {}),
    ("carried_grid", "tests.mech.test_r1_chains", "Carried", {}, {"grid": True}),
    ("on_axis", "tests.mech.test_r1_chains", "OnAxis", {}, {}),
    ("on_axis_grid", "tests.mech.test_r1_chains", "OnAxis", {}, {"grid": True}),
    ("lifted", "tests.mech.test_r1_chains", "Lifted", {}, {}),
    ("gantry", "tests.mech.test_r1_chains", "Gantry", {}, {}),
    ("gantry_three", "tests.mech.test_r1_chains", "Gantry", {}, {"three": True}),
    ("tray", "tests.mech.test_r1_chains", "Tray", {}, {}),
    ("tray_bare", "tests.mech.test_r1_chains", "Tray", {}, {"tray": False}),
    ("tray_into", "tests.mech.test_r1_chains", "Tray", {"top": 0.5}, {}),
    ("tray_upper", "tests.mech.test_r1_chains", "Tray", {"block_x": -100}, {"over": -150}),
    ("on_gantry", "tests.mech.test_r1_chains", "OnGantry", {}, {}),
    ("carried_tray", "tests.mech.test_r1_chains", "CarriedTray", {}, {}),
    ("lid", "tests.mech.test_r1_chains", "Lid", {}, {}),
    ("bench", "tests.mech.test_w1_chain_mounts", "Bench", {}, {}),
    ("hooded", "tests.mech.test_w1_chain_mounts", "Hooded", {}, {}),
    ("tethered", "tests.mech.test_w1_chain_mounts", "Tethered", {}, {}),
    ("looped", "tests.mech.test_w1_chain_mounts", "Looped", {}, {}),
]

CHECKS = [("router_turns", "examples/router", "parts/router.py", ("turns",))]

# (key, example module path, the spring's name there, the ranges its checks read: (shortest, longest) mm)
SPRINGS = [
    ("valve", "examples/valve/parts/valve.py", "SPRING", ((24.0, 30.0), (20.0, 46.0))),
    ("diaphragm", "examples/valve/parts/diaphragm.py", "SPRING", ((26.0, 33.0), (30.0, 50.0))),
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


def _rel(obj, root: Path | None = None):
    """`obj` with every string holding `root` or the repo made relative (a checkout's place is no part of it)."""
    if isinstance(obj, str):
        out = obj.replace(str(REPO) + os.sep, "")
        return out.replace(str(root) + os.sep, "") if root is not None else out
    if isinstance(obj, list):
        return [_rel(x, root) for x in obj]
    if isinstance(obj, dict):
        return {k: _rel(v, root) for k, v in obj.items()}
    return obj


def _compare(key: str, got: dict) -> None:
    if RECORD:
        _write(key, got)
        return
    want = _golden().get(key)
    assert want is not None, f"no golden for {key}: record it (AICAD_RECORD_GOLDEN=1)"
    for part in got:
        g, w = got[part], want[part]
        if isinstance(g, list) and isinstance(w, list):  # float noise apart (`tests.golden_compare`)
            assert_entries(key, part, g, w, limit=3000)
        assert (found := mismatch(g, w, part)) is None, f"{key} {part} differs: {found}"
    assert set(got) == set(want), key


def _reply(result, root=None) -> dict:
    reply = result.to_dict()
    return {"checks": _rel(unlevelled(reply["checks"]), root), "diagnostics": _rel(reply["diagnostics"], root)}


@pytest.mark.parametrize("key,module,cls,params,attrs", RIGS, ids=[r[0] for r in RIGS])
def test_chain_rig_results_unchanged(key, module, cls, params, attrs):
    import importlib

    from aicad import build, mm

    kind = getattr(importlib.import_module(module), cls)
    if attrs:
        kind = type(cls, (kind,), {k: (v * mm if k in ("over",) else v) for k, v in attrs.items()})
    rig = kind(**{k: v * mm for k, v in params.items()})
    got = _reply(swept_in_full(build)(rig))  # the sweeps in full, as recorded
    assert got["checks"], f"{key}: no check ran"
    _compare(f"rig:{key}", got)


@pytest.mark.slow
@pytest.mark.parametrize("key,example,target,only", CHECKS, ids=[c[0] for c in CHECKS])
def test_router_turns_unchanged(key, example, target, only, tmp_path):
    from aicad import build_file

    root = Path(shutil.copytree(REPO / example, tmp_path / Path(example).name, ignore=IGNORE))
    got = _reply(build_file(target, root=root, only=list(only), level="heavy"), root)  # swept in full, as recorded
    assert got["checks"], f"{key}: no check ran"
    _compare(f"checks:{key}", got)


def _num(x):
    if isinstance(x, float):
        return repr(x) if math.isnan(x) or math.isinf(x) else round(x, 9)
    return x


def _spring_reading(spring, ranges) -> dict:
    from aicad import mm

    out = {"name": spring.name, "rate": _num(spring.rate.value), "solid": _num(spring.solid.value),
           "shortest": _num(spring.shortest.value), "k": _num(spring.k), "Rm": _num(spring.Rm),
           "buckling": _num(spring.buckling_deflection), "forces": [], "stresses": [], "checks": []}
    for lo, hi in ranges:
        for L in (lo, (lo + hi) / 2, hi):
            out["forces"].append(_num(spring.force(L * mm).value))
            out["stresses"].append(_num(spring.stress(L * mm)))
        for guided in (False, True):
            for c in spring.checks(lo * mm, hi * mm, axis_guided=guided, name="s"):
                out["checks"].append(_rel({k: _num(v) if isinstance(v, float) else v
                                           for k, v in c.to_dict().items()} if hasattr(c, "to_dict") else repr(c)))
        for cycles in (1e5, 1e7):
            for c in spring.fatigue_checks(lo * mm, hi * mm, cycles=cycles, name="s"):
                out["checks"].append(_rel(c.to_dict() if hasattr(c, "to_dict") else repr(c)))
    return out


@pytest.mark.parametrize("key,path,name,ranges", SPRINGS, ids=[s[0] for s in SPRINGS])
def test_compression_springs_unchanged(key, path, name, ranges):
    import ast

    from aicad.kits import mech
    from aicad import mm

    tree = ast.parse((REPO / path).read_text())
    [node] = [n for n in tree.body if isinstance(n, ast.Assign) and any(getattr(t, "id", None) == name
                                                                          for t in n.targets)]
    spring = eval(compile(ast.Expression(node.value), path, "eval"), {"mech": mech, "mm": mm})
    _compare(f"spring:{key}", {"reading": _spring_reading(spring, ranges)})
