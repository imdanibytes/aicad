"""The reply schema (plan 1d Task 1, spec §4.3, §5.6, §6): every result and
every worker message carries `"schema": 1`, quantities are `{"value",
"unit"}` in structured output, bounds are `{"op", "value"}`, the text form
shows sources relative to the project root, and the same project reads the
same in-process and through the worker."""
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from aicad import Box, Part, build, mm, deg
from aicad.cache import BuildCache
from aicad.checks import CheckResult
from aicad.core.units import Bound, Quantity, UnitError
from aicad.diagnostics import Diagnostic, format_result
from aicad.errors import _plain
from aicad.project import build_file

FIXTURES = Path(__file__).parent / "fixtures" / "projects"


@pytest.fixture
def rig(tmp_path) -> Path:
    """A copy of the schema project: a warning, an info, and three failed checks."""
    return Path(shutil.copytree(FIXTURES / "schema", tmp_path / "schema"))


@pytest.fixture
def enclosure(tmp_path) -> Path:
    return Path(shutil.copytree(FIXTURES / "enclosure", tmp_path / "enclosure"))


def _is_quantity(value, unit: str) -> bool:
    return (isinstance(value, dict) and set(value) == {"value", "unit"} and value["unit"] == unit
            and isinstance(value["value"], float))


# --- quantities: area and volume ----------------------------------------------------------------


def test_area_and_volume_quantities_read_with_units():
    assert str(Quantity(1000.0, "volume")) == "1000mm³"
    assert str(Quantity(12.5, "area")) == "12.5mm²"


def test_area_and_volume_arithmetic_stays_unit_safe():
    v = Quantity(10.0, "volume")
    assert v + Quantity(5.0, "volume") == Quantity(15.0, "volume")
    assert v * 2 == Quantity(20.0, "volume")
    assert v > Quantity(1.0, "volume")
    with pytest.raises(UnitError):
        v + 1 * mm
    with pytest.raises(UnitError):
        v < Quantity(1.0, "area")


def test_quantities_are_value_unit_dicts():
    assert _plain(3 * mm) == {"value": 3.0, "unit": "mm"}
    assert _plain(45 * deg) == {"value": 45.0, "unit": "deg"}
    assert _plain(Quantity(2.0, "area")) == {"value": 2.0, "unit": "mm2"}
    assert _plain(Quantity(1000.0, "volume")) == {"value": 1000.0, "unit": "mm3"}
    assert _plain(Quantity(math.nan, "length")) == {"value": None, "unit": "mm"}
    assert _plain((1 * mm, 2 * mm)) == [{"value": 1.0, "unit": "mm"}, {"value": 2.0, "unit": "mm"}]


def test_stress_and_force_quantities_read_and_stay_unit_safe():
    # M2e Task 9: a spec card's design values, a bending stress in MPa and a withdrawal load in newtons
    fb, p = Quantity(6.0329, "stress"), Quantity(2319.42, "force")
    assert (str(fb), str(p)) == ("6.0329MPa", "2319.42N")
    assert _plain(fb) == {"value": 6.0329, "unit": "MPa"} and _plain(p) == {"value": 2319.42, "unit": "N"}
    assert fb * 1.5 == Quantity(6.0329 * 1.5, "stress") and (p + p).dim == "force" and p / p == 1.0
    with pytest.raises(UnitError, match="cannot add"):
        fb + 3 * mm
    with pytest.raises(UnitError):
        p < fb  # noqa: B015


def test_bounds_are_op_value_dicts_and_read_as_before():
    b = Bound(">=", 4 * mm)
    assert str(b) == ">= 4mm"
    assert _plain(b) == {"op": ">=", "value": {"value": 4.0, "unit": "mm"}}
    assert str(Bound(">", 0)) == "> 0" and _plain(Bound(">", 0)) == {"op": ">", "value": 0}
    size = Bound("<=", (220 * mm, 220 * mm, 250 * mm))
    assert str(size) == "<= 220mm x 220mm x 250mm"
    assert _plain(size) == {"op": "<=", "value": [{"value": v, "unit": "mm"} for v in (220.0, 220.0, 250.0)]}


def test_a_bad_bound_operator_is_an_aicad_error():
    from aicad.errors import AicadError

    with pytest.raises(AicadError):
        Bound("~", 1 * mm)


# --- to_dict() contracts ------------------------------------------------------------------------

DIAGNOSTIC_KEYS = {"level", "code", "path", "source", "message", "measured", "expected", "location",
                   "suppressed_reason", "subject"}
CHECK_KEYS = {"status", "name", "path", "source", "message", "measured", "expected", "code", "location"}
RESULT_KEYS = {"schema", "ok", "diagnostics", "checks", "cache", "tree", "profile", "skills",
               "cards",  # cards: M2e Task 4
               "level", "above"}  # check levels: a build that ran its checks


def test_diagnostic_to_dict_keys():
    d = Diagnostic("warning", "thin-wall", "plate", "thin", measured=0.5 * mm, expected=Bound(">=", 0.8 * mm))
    out = d.to_dict()
    assert set(out) == DIAGNOSTIC_KEYS
    assert _is_quantity(out["measured"], "mm")
    assert out["expected"] == {"op": ">=", "value": {"value": 0.8, "unit": "mm"}}
    # the optional fields appear only when set
    assert set(Diagnostic("error", "x", "p", "m", cause="c", detail="d").to_dict()) == DIAGNOSTIC_KEYS | {
        "cause", "detail"}


def test_check_result_to_dict_keys():
    out = CheckResult("c", "p", "pass", "ok", measured=Quantity(3.0, "volume")).to_dict()
    assert set(out) == CHECK_KEYS
    assert _is_quantity(out["measured"], "mm3")


def test_build_result_to_dict_carries_the_schema_and_every_key():
    class Plain(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    out = build(Plain()).to_dict()
    assert set(out) == RESULT_KEYS
    assert out["schema"] == 1 and out["cache"] is None
    assert out["profile"] == {"process": "none", "material": None}
    cached = build(Plain(), cache=BuildCache(None)).to_dict()
    assert set(cached["cache"]) == {"hits", "misses"}


def test_measured_and_expected_are_structured_in_a_real_build(rig):
    out = build_file("parts/rig.py", root=rig).to_dict()
    json.dumps(out, allow_nan=False)
    thin = next(d for d in out["diagnostics"] if d["code"] == "thin-wall")
    assert thin["measured"] == {"value": 0.5, "unit": "mm"}
    assert thin["expected"] == {"op": ">=", "value": {"value": 0.8, "unit": "mm"}}
    checks = {c["name"]: c for c in out["checks"]}
    assert checks["no_interference(a, b)"]["measured"] == {"value": pytest.approx(1000.0), "unit": "mm3"}
    assert checks["no_interference(a, b)"]["expected"] == {"value": 0.0, "unit": "mm3"}
    assert checks["min_wall"]["expected"] == {"op": ">=", "value": {"value": 0.8, "unit": "mm"}}
    assert checks["screw reach"]["measured"] == {"value": 3.0, "unit": "mm"}
    assert checks["screw reach"]["expected"] == ">= 4mm"  # the user's own value, as given
    for item in out["diagnostics"] + out["checks"]:
        assert item["source"] is None or Path(item["source"].rpartition(":")[0]).is_absolute()


def test_overhang_and_build_volume_are_structured():
    class Tower(Part):
        process = "fdm"

        def build(self):
            self.body = Box(300 * mm, 20 * mm, 20 * mm)

    out = build(Tower()).to_dict()
    [d] = [d for d in out["diagnostics"] if d["code"] == "exceeds-build-volume"]
    assert d["measured"] == [{"value": v, "unit": "mm"} for v in (300.0, 20.0, 20.0)]
    assert d["expected"]["op"] == "<=" and len(d["expected"]["value"]) == 3


# --- text form: sources relative to the project root ------------------------------------------


def test_build_file_text_is_relative_to_the_project_root_from_any_cwd(rig, tmp_path, monkeypatch):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    result = build_file(str(rig / "parts" / "rig.py"))
    lines = str(result).splitlines()
    assert lines[1].startswith("parts/rig.py:")  # L1: after the counts line
    assert format_result(result) == str(result)


def test_without_a_root_sources_read_relative_to_the_cwd():
    class Thin(Part):
        process = "fdm"

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 0.5 * mm)

    text = str(build(Thin()))
    assert text.splitlines()[1].startswith("tests/test_schema.py:")  # the suite runs from the repo root; L1: row 1


# --- worker messages ----------------------------------------------------------------------------


def _raw(requests: list) -> list[dict]:
    proc = subprocess.run(
        [sys.executable, "-m", "aicad.worker"], input="\n".join(requests) + "\n", capture_output=True, text=True,
        timeout=300,
    )
    assert proc.returncode == 0, proc.stderr[-2000:]
    return [json.loads(line) for line in proc.stdout.splitlines()]


def test_every_worker_message_carries_the_schema_and_its_keys(rig):
    lines = _raw([
        json.dumps({"id": 1, "action": "build", "target": "parts/rig.py", "root": str(rig)}),
        json.dumps({"id": 2, "action": "ping"}),
        "not json",
        json.dumps({"id": 3, "action": "fly"}),
    ])
    for message in lines:
        json.dumps(message, allow_nan=False)
        assert message["schema"] == 1
    ready, *rest = lines
    assert set(ready) == {"schema", "ready", "pid"} and ready["ready"] is True and isinstance(ready["pid"], int)
    progress = [m for m in rest if "progress" in m]
    assert progress
    for m in progress:
        assert set(m) == {"schema", "id", "progress"}
        p = m["progress"]
        assert p["stage"] in {"record", "evaluate", "lint", "checks"}
        assert set(p) in ({"stage", "part", "source"}, {"stage", "part", "feature", "source"},
                          {"stage", "part", "check", "source"})
        assert "feature" not in p or p["stage"] == "evaluate"
        assert "check" not in p or p["stage"] == "checks"
    [result] = [m for m in rest if "result" in m]
    assert set(result) == {"schema", "id", "result", "text", "cache"}
    assert set(result["result"]) == RESULT_KEYS and result["result"]["schema"] == 1
    measured = [m["progress"]["check"] for m in progress if "check" in m["progress"]]
    assert measured and set(measured) <= {f"{c['path']}: {c['name']}" for c in result["result"]["checks"]}
    assert set(result["cache"]) == {"dir", "entries", "memory_bytes", "up_to_date"}  # build tasks: nothing measured
    assert isinstance(result["text"], str)
    [pong] = [m for m in rest if "pong" in m]
    assert set(pong) == {"schema", "id", "pong", "pid"}
    errors = [m for m in rest if "error" in m]
    assert [e["id"] for e in errors] == [None, 3]
    for e in errors:
        assert set(e) == {"schema", "id", "error"}
        assert set(e["error"]) == {"type", "code", "message", "traceback"}
        assert e["error"]["code"] == "worker-error" and e["error"]["traceback"] is None


def test_an_aicad_bug_is_an_error_reply_with_the_same_keys(monkeypatch):
    import io

    import aicad.project
    from aicad.worker import Worker

    def broken(*args, **kwargs):
        raise RuntimeError("an aicad bug")

    monkeypatch.setattr(aicad.project, "build_file", broken)
    worker = Worker(io.StringIO())
    worker.handle(json.dumps({"id": 4, "action": "build", "target": "x.py"}))
    reply = json.loads(worker.out.getvalue().splitlines()[-1])
    assert reply["schema"] == 1 and set(reply["error"]) == {"type", "code", "message", "traceback"}
    assert reply["error"]["code"] == "worker-error" and "an aicad bug" in reply["error"]["traceback"]


def test_a_nested_record_returning_emits_no_progress_line(enclosure):
    lines = _raw([json.dumps({"id": 1, "action": "build", "target": "parts/enclosure.py", "root": str(enclosure)})])
    records = [m["progress"]["part"] for m in lines if m.get("progress", {}).get("stage") == "record"]
    assert sorted(records) == ["enclosure", "enclosure.lid", "enclosure.pcb"]


def test_a_synthetic_failure_has_the_result_keys(rig):
    from aicad.client import synthetic_reply, failure_diagnostic

    reply = synthetic_reply(failure_diagnostic(progress=None, target="parts/rig.py", returncode=-11), rig)
    json.dumps(reply, allow_nan=False)
    assert reply["schema"] == 1 and set(reply) == {"schema", "result", "text", "cache"}
    assert set(reply["result"]) == RESULT_KEYS - {"level", "above"}  # its checks never ran: at no level


def test_a_synthetic_failure_reads_relative_to_the_project_root(rig, tmp_path, monkeypatch):
    from aicad.client import synthetic_reply, failure_diagnostic

    monkeypatch.chdir(tmp_path)
    source = f"{rig / 'parts' / 'rig.py'}:16"
    progress = {"stage": "record", "part": "rig", "source": source}
    target = str(rig / "parts" / "rig.py")
    reply = synthetic_reply(failure_diagnostic(progress=progress, target=target, returncode=-11), None, target)
    assert reply["text"].splitlines()[1].startswith("parts/rig.py:16")


# --- parity: in-process and through the worker --------------------------------------------------


def test_the_same_project_reads_the_same_in_process_and_through_the_worker(rig, tmp_path, monkeypatch):
    from aicad.client import WorkerClient

    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    target = str(rig / "parts" / "rig.py")
    local = build_file(target, overrides={"reach": "3.5mm"}, cache=BuildCache(None), level="edit")
    with WorkerClient() as client:
        reply = client.build(target, overrides={"reach": "3.5mm"})
    assert reply["result"] == json.loads(json.dumps(local.to_dict()))
    assert reply["text"] == str(local)
    assert reply["text"].splitlines()[1].startswith("parts/rig.py:")
