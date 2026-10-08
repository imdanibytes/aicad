"""tools/compare_builds.py: what two dumps of the same builds disagree on."""
import importlib.util
import json
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "compare_builds.py"
spec = importlib.util.spec_from_file_location("compare_builds", TOOL)
compare_builds = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare_builds)


def _build(**changes):
    out = {"seconds": 1.0, "ok": True, "geometry": "sha256:a",
           "checks": [{"path": "p", "name": "gap", "status": "pass", "message": "m",
                       "measured": {"value": 1.0, "unit": "mm"}, "expected": None, "location": [0.0, 0.0, 3.0]}],
           "diagnostics": [{"level": "warning", "code": "thin-wall", "path": "p", "message": "w",
                            "location": [1.0, 2.0, 3.0], "suppressed_reason": None}]}
    out.update(changes)
    return out


def test_numbers_agree_within_the_tolerance_and_text_exactly():
    assert compare_builds.close({"value": 1.0}, {"value": 1.0 + 1e-9}, 1e-6)
    assert not compare_builds.close({"value": 1.0}, {"value": 1.001}, 1e-6)
    assert not compare_builds.close("0.5mm", "0.50mm", 1e-6)


def test_each_kind_of_difference_is_named():
    base = {"a.py": _build(), "b.py": _build(), "c.py": _build()}
    moved = _build()
    moved["checks"][0]["location"] = [0.0, 0.0, 1.5]
    new = {"a.py": _build(geometry="sha256:b"), "b.py": moved}
    got = compare_builds.differences(base, new, 1e-6, ignore_location=False)
    assert got == {"a.py": ["geometry differs"], "b.py": ["checks differ"], "c.py": ["missing from one run"]}
    assert compare_builds.differences(base, {**new, "c.py": _build()}, 1e-6, ignore_location=True)["b.py"] == []


def test_diagnostics_ok_and_geometry_differences_are_named():
    changed = _build(ok=False)
    changed["diagnostics"][0]["message"] = "other"
    got = compare_builds.differences({"a.py": _build(), "b.py": _build()}, {"a.py": changed, "b.py": _build(ok=False)},
                                     1e-6, ignore_location=False)
    assert got == {"a.py": ["ok differs", "diagnostics differ"], "b.py": ["ok differs"]}


def test_no_geometry_on_both_sides_is_equal():
    one = {"a.py": _build(geometry=None, ok=False)}
    assert compare_builds.differences(one, {"a.py": _build(geometry=None, ok=False)}, 1e-6, False) == {"a.py": []}


def test_nan_equals_nan():
    nan = float("nan")
    assert compare_builds.close(nan, float("nan"), 1e-6)
    assert compare_builds.close({"v": [nan]}, {"v": [nan]}, 1e-6)
    assert not compare_builds.close(nan, 1.0, 1e-6)


def test_compare_exits_1_when_different_and_0_when_same(tmp_path, capsys):
    a, b, c = (tmp_path / f"{n}.json" for n in "abc")
    a.write_text(json.dumps({"builds": {"x.py": _build()}}))
    b.write_text(json.dumps({"builds": {"x.py": _build()}}))
    c.write_text(json.dumps({"builds": {"x.py": _build(geometry="sha256:b")}}))
    assert compare_builds.compare(str(a), str(b), 1e-6, False) == 0
    assert compare_builds.compare(str(a), str(c), 1e-6, False) == 1
    assert "1 differ" in capsys.readouterr().out


def test_dump_takes_warm():
    args = compare_builds.parser().parse_args(["dump", "--warm", "out.json", "a", "b"])
    assert (args.warm, args.out, args.roots) == (True, "out.json", ["a", "b"])
    assert compare_builds.parser().parse_args(["dump", "out.json"]).warm is False
