"""M6c's scale fixture (spec 2026-10-24-aicad-m6c-scale-design.md §1): `tests/fixtures/machine_scale` has the counts its
docstring states and builds with every check passing."""
from pathlib import Path

import pytest

from aicad import build_file
from aicad.core.part import Assembly

ROOT = Path(__file__).resolve().parent / "fixtures" / "machine_scale"


def _leaves(built, in_pattern=False):
    if not built.children and not isinstance(built.part, Assembly):
        yield built.part, in_pattern
    for child in built.children.values():
        yield from _leaves(child, in_pattern or child.part.path.endswith("]"))


@pytest.fixture(scope="module")
def result():
    return build_file(str(ROOT / "parts" / "machine_scale.py"), root=str(ROOT))


def test_the_fixture_has_300_parts_of_12_classes_250_in_patterns(result):
    leaves = list(_leaves(result.built))
    assert len(leaves) == 300
    assert sum(patterned for _, patterned in leaves) == 250
    assert len({type(part) for part, _ in leaves}) == 12


def test_the_fixture_builds_with_every_check_passing(result):
    assert result.ok, str(result)
    assert result.checks and all(c.passed for c in result.checks)
