"""`aicad.determinism.check_determinism` (spec §5.4): loads a part twice,
each time as a fresh import, builds each, and flags a `nondeterministic-build`
error diagnostic naming the first differing entry when the two builds
disagree."""
from pathlib import Path

from aicad.determinism import check_determinism
from aicad.diagnostics import STOPPING

FIXTURES = Path(__file__).parent / "fixtures" / "projects"
ENCLOSURE = FIXTURES / "enclosure"
RANDOMNESS = FIXTURES / "randomness"


def test_nondeterministic_build_is_registered():
    assert "nondeterministic-build" in STOPPING


def test_a_deterministic_part_has_no_diagnostics():
    assert check_determinism("parts/enclosure.py", root=ENCLOSURE) == []


def test_a_deterministic_child_part_has_no_diagnostics():
    assert check_determinism("parts/pcb.py", root=ENCLOSURE) == []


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
