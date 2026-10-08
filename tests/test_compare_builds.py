"""tools/compare_builds.py: what two dumps of the same builds disagree on."""
import importlib.util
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
