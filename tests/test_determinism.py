"""`aicad.determinism.check_determinism` (spec §5.4): loads a part twice,
each time as a fresh import, builds each, and flags a `nondeterministic-build`
error diagnostic naming the first differing entry when the two builds
disagree."""
from pathlib import Path

import pytest

from aicad.determinism import check_determinism
from aicad.diagnostics import STOPPING

FIXTURES = Path(__file__).parent / "fixtures" / "projects"
ENCLOSURE = FIXTURES / "enclosure"
RANDOMNESS = FIXTURES / "randomness"
EXAMPLES = Path(__file__).parent.parent / "examples"
M2A_PROJECTS = [(EXAMPLES / "enclosure", "parts/enclosure.py"), (EXAMPLES / "bookshelf", "parts/bookshelf.py")]


def test_nondeterministic_build_is_registered():
    assert "nondeterministic-build" in STOPPING


def test_a_deterministic_part_has_no_diagnostics():
    assert check_determinism("parts/enclosure.py", root=ENCLOSURE) == []


def test_a_deterministic_child_part_has_no_diagnostics():
    assert check_determinism("parts/pcb.py", root=ENCLOSURE) == []


@pytest.mark.parametrize(("root", "target"), M2A_PROJECTS, ids=["m2a_enclosure", "m2a_bookshelf"])
def test_the_m2a_projects_are_deterministic(root, target):
    """§8.9: the M2a proof projects (assemblies, patterns, datums and joints)
    build the same twice, each time from a fresh import."""
    assert check_determinism(target, root=root) == []


M2B_PRACTICE = FIXTURES / "m2b_practice"
M2B_PARTS = [(M2B_PRACTICE, f"parts/{name}.py") for name in ("gridfinity_bin", "control_knob", "pipe_flange",
                                                              "picture_frame")]
M2B_PARTS.append((FIXTURES / "m2b_wheelset", "parts/display.py"))


@pytest.mark.parametrize(("root", "target"), M2B_PARTS, ids=[t for _, t in M2B_PARTS])
def test_the_m2b_practice_parts_are_deterministic(root, target):
    """The M2b practice parts and the wheelset showcase (tapered extrudes,
    revolves of path sketches, a chamfered bore, mitred rails as a part
    pattern) build the same twice, each time from a fresh import."""
    assert check_determinism(target, root=root) == []


def test_random_dot_random_is_flagged():
    [diagnostic] = check_determinism("parts/wobbly.py", root=RANDOMNESS)
    assert diagnostic.level == "error"
    assert diagnostic.code == "nondeterministic-build"
    assert diagnostic.path == "wobbly"
    assert "volume differs between two builds" in diagnostic.message
    assert diagnostic.message.startswith("wobbly:")
    assert diagnostic.message.endswith(
        "build() must not use randomness, the clock, or files outside the project"
    )
    assert diagnostic.source is not None


def test_each_call_is_a_fresh_import(tmp_path):
    """Two calls of `check_determinism` are themselves independent fresh
    imports, not reusing a cached module from a previous call."""
    import shutil

    project = tmp_path / "randomness"
    shutil.copytree(RANDOMNESS, project)
    first = check_determinism("parts/wobbly.py", root=project)
    second = check_determinism("parts/wobbly.py", root=project)
    assert len(first) == 1 and len(second) == 1


# --- values that straddle the 1e-6 rounding boundary --------------------------------------------


def _solid(volume: float, area: float, x: float) -> dict:
    return {
        "path": "part",
        "volume": volume,
        "bounds": [0.0, 0.0, 0.0, 10.0, 10.0, 10.0],
        "faces": [{"surface": "GeomAbs_Plane", "area": area, "centroid": [x, 5.0, 10.0], "normal": [0.0, 0.0, 1.0],
                   "tags": ["part.base.top"]}],
    }


def test_values_that_merely_straddle_a_rounding_boundary_are_not_a_difference():
    from aicad.determinism import _first_difference

    # round(1000.0000004999, 6) == 1000.0 and round(1000.0000005001, 6) == 1000.000001
    a = [_solid(1000.0, 100.0, 5.0)]
    b = [_solid(1000.000001, 100.000001, 5.000001)]
    assert _first_difference(a, b) is None


def test_a_difference_beyond_the_tolerance_is_reported():
    from aicad.determinism import _first_difference

    assert _first_difference([_solid(1000.0, 100.0, 5.0)], [_solid(1000.01, 100.0, 5.0)]) == (
        "part", "volume differs between two builds (1000.0 vs 1000.01)"
    )
    assert _first_difference([_solid(1000.0, 100.0, 5.0)], [_solid(1000.0, 100.0, 5.00001)])[1].startswith(
        "face centroid differs"
    )


def test_the_tolerance_is_relative_for_large_values():
    from aicad.determinism import _first_difference

    # 1e-6 * 1e6 = 1: a difference of 0.5 in a million is within it, 2 is not
    assert _first_difference([_solid(1e6, 100.0, 5.0)], [_solid(1e6 + 0.5, 100.0, 5.0)]) is None
    assert _first_difference([_solid(1e6, 100.0, 5.0)], [_solid(1e6 + 2, 100.0, 5.0)]) is not None


def test_fingerprints_that_differ_only_by_rounding_are_not_flagged(monkeypatch):
    import aicad.determinism as determinism

    fingerprints = iter(["one", "two"])
    describes = iter([[_solid(1000.0, 100.0, 5.0)], [_solid(1000.000001, 100.000001, 5.000001)]])
    monkeypatch.setattr(determinism, "fingerprint", lambda built: next(fingerprints))
    monkeypatch.setattr(determinism, "describe", lambda built: next(describes))
    assert check_determinism("parts/enclosure.py", root=ENCLOSURE) == []


def test_identical_fingerprints_skip_the_tolerance_compare(monkeypatch):
    import aicad.determinism as determinism

    def fail(built):
        raise AssertionError("describe() should not run when the fingerprints match")

    monkeypatch.setattr(determinism, "describe", fail)
    assert check_determinism("parts/enclosure.py", root=ENCLOSURE) == []


def test_the_randomness_fixture_differs_by_a_large_amount():
    [diagnostic] = check_determinism("parts/wobbly.py", root=RANDOMNESS)
    volumes = [float(v) for v in diagnostic.message.split("(")[1].split(")")[0].split(" vs ")]
    assert abs(volumes[0] - volumes[1]) > 1.0  # far beyond any rounding tolerance


# --- builds that are not ok (m1c final review, item 3) ------------------------------------------


def test_a_nondeterministic_part_with_a_failing_check_is_still_flagged():
    [diagnostic] = check_determinism("parts/wobbly_failing.py", root=RANDOMNESS)
    assert diagnostic.code == "nondeterministic-build"
    assert diagnostic.path == "wobbly_failing"


def test_a_deterministic_part_with_a_failing_check_and_a_warning_has_no_diagnostics():
    from aicad.project import build_file

    result = build_file("parts/steady_failing.py", root=RANDOMNESS)
    assert not result.ok and result.built is not None
    assert any(d.level == "warning" for d in result.diagnostics)
    assert check_determinism("parts/steady_failing.py", root=RANDOMNESS) == []


def test_a_build_that_fails_with_an_error_returns_its_diagnostics():
    [diagnostic] = check_determinism("parts/broken.py", root=RANDOMNESS)
    assert (diagnostic.code, diagnostic.message) == ("user-code-error", "ValueError: nope")


# --- what the two builds run --------------------------------------------------------------------------------------


def test_the_two_builds_run_no_checks_as_only_their_geometry_is_compared(monkeypatch):
    """The check compares geometry fingerprints only, so its two builds skip the model's checks (most of a machine's
    build: the router's reach and turns), as `measure` and `render` do; a failing check never stopped it anyway."""
    import aicad._build

    calls = []
    real = aicad._build.run_checks
    monkeypatch.setattr(aicad._build, "run_checks", lambda *args, **kwargs: calls.append(1) or real(*args, **kwargs))
    assert check_determinism("parts/steady_failing.py", root=RANDOMNESS) == []
    [diagnostic] = check_determinism("parts/wobbly_failing.py", root=RANDOMNESS)
    assert diagnostic.code == "nondeterministic-build"
    assert calls == []
