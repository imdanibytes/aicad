"""E7 (engine spec `docs/superpowers/specs/2026-11-14-aicad-mechanism-engine-design.md` §2.7, §3, §4 row E7): the
identity oracle for moving the CNC layer (grbl and FluidNC, spindles, cutters and collets, `tip_ok`, the homing
defaults) into `aicad.kits.cnc` (spec §3: every existing result, value and message unchanged).

Recorded on master's code before E7 changes anything: every example that touches the moved code (the router, its weak
variant, the plotters, HTMCNC; the mouse's limit switch; the motors of the drill, gripper, slide and stage), built
with every check, each check result and diagnostic as its JSON reply gives it, sources relative to the example; and
for the router, what the fab pack writes of its controller (`controller/` and the notes and gaps it feeds), read from
the same build.

Re-record (only on purpose):

    AICAD_RECORD_GOLDEN=1 uv run pytest tests/test_e7_cnc_golden.py
"""
import gzip
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

import pytest

from tests.golden_compare import as_recorded, assert_entries, mismatch, unlevelled

REPO = Path(__file__).resolve().parents[1]
GOLDEN = Path(__file__).resolve().parent / "fixtures" / "golden" / "e7_cnc.json.gz"
RECORD = os.environ.get("AICAD_RECORD_GOLDEN") == "1"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "exports", "renders", "fab")

# (key, project, target)
TARGETS = [
    ("router", "examples/router", "parts/router.py"),
    ("weak_router", "examples/router", "variants/weak_router.py"),
    ("htmcnc", "examples/htmcnc", "parts/htmcnc.py"),
    ("plotter", "examples/plotter", "parts/plotter.py"),
    ("plotter_axis", "examples/plotter_axis", "parts/axis.py"),
    ("mouse", "examples/mouse", "parts/mouse.py"),
    ("drill", "examples/drill", "parts/drill.py"),
    ("gripper", "examples/gripper", "parts/gripper.py"),
    ("slide", "examples/slide", "parts/slide.py"),
    ("stage", "examples/stage", "parts/stage.py"),
]


def _golden() -> dict:
    if not GOLDEN.exists():
        return {}
    with gzip.open(GOLDEN, "rt", encoding="utf-8") as f:
        return json.load(f)


def _write(key: str, value) -> None:
    """Add `key` to the golden, under a lock: the targets record in parallel (`-n`)."""
    import fcntl

    GOLDEN.parent.mkdir(parents=True, exist_ok=True)
    with open(Path(tempfile.gettempdir()) / "aicad-e7-golden.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = _golden()
        data[key] = value
        with gzip.open(GOLDEN, "wt", encoding="utf-8") as f:
            json.dump(data, f, sort_keys=True, indent=0)


def _rel(obj, root: Path):
    if isinstance(obj, str):  # the build_file call's own line (a plotter check's source) is this file's, or
        # `as_recorded`'s (which makes the call), not the model's
        return re.sub(r"tests/(?:test_e7_cnc_golden|golden_compare)\.py:\d+", "<the build_file call>",
                      obj.replace(str(root) + os.sep, "").replace(str(REPO) + os.sep, ""))
    if isinstance(obj, (list, tuple)):
        return [_rel(x, root) for x in obj]
    if isinstance(obj, dict):
        return {k: _rel(v, root) for k, v in obj.items()}
    return obj


def _controller(result) -> dict:
    """What the fab pack writes of the controller (`kernel.fab_export.export_fab`), without the rest of the pack."""
    from aicad.kits.cnc import controller_tables as fc
    from aicad.kits.cnc.controller import FIRMWARES
    from aicad.kits.cnc.kernel.fab_controller import commissioning, controller_gaps, fluidnc_pins, settings_of
    from aicad.electrics.kernel.fab_electrics import seek_only_gaps
    from aicad.kernel.fab_export import _notes, kit_packs

    settings = settings_of(result)
    assert settings is not None, "the router's controller_ok did not pass"
    pins = fluidnc_pins(result, settings)
    return {
        "grbl": fc.grbl_text(settings),
        "fluidnc": fc.fluidnc_text(settings, pins),
        "readme": fc.readme_text(settings, FIRMWARES[settings.firmware].what, pins, commissioning(result, settings)),
        "gaps": [[g.where, g.what, g.fill] for g in controller_gaps(settings, pins)],
        "seek_only_gaps": [[g.where, g.what, g.fill] for g in seek_only_gaps(result)],
        "notes": {str(k): v for k, v in _notes(result, kit_packs(result)).items()},
    }


@pytest.mark.slow
@pytest.mark.parametrize("key,project,target", TARGETS, ids=[c[0] for c in TARGETS])
def test_cnc_results_unchanged(key, project, target, tmp_path):
    from aicad import build_file

    root = Path(shutil.copytree(REPO / project, tmp_path / Path(project).name, ignore=IGNORE))
    # check levels: at heavy, the level the golden was recorded at (every check at its exact form), its build_order
    # left out as it was then
    result = as_recorded(build_file)(target, root=root)
    reply = result.to_dict()
    got = {"checks": _rel(unlevelled(reply["checks"]), root),
           "diagnostics": _rel(reply["diagnostics"], root)}
    if key == "router":
        got["controller"] = _rel(_controller(result), root)
    assert got["checks"], f"{key}: no check ran"
    if RECORD:
        _write(key, got)
        return
    want = _golden().get(key)
    assert want is not None, f"no golden for {key}: record it (AICAD_RECORD_GOLDEN=1)"
    for part in ("checks", "diagnostics"):  # float noise apart (`tests.golden_compare`)
        assert_entries(key, part, got[part], want[part])
    found = mismatch(got.get("controller"), want.get("controller"), "controller")
    assert found is None, f"{key}: the controller's fab output differs: {found}"
